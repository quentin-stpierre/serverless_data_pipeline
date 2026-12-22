"""BigQuery repository querying flight_marts tables for dashboard and detail analytics."""

from __future__ import annotations

from datetime import date, time
import logging
from typing import Any

from google.cloud import bigquery

from app.schemas import (
    DashboardMetrics,
    ItineraryRecord,
    PriceHistoryPoint,
    SparklinePoint,
)

logger = logging.getLogger(__name__)


def _fmt_date(value: Any) -> str | None:
    if value is None:
        return None
    if isinstance(value, date):
        return value.isoformat()
    return str(value)


def _fmt_time(value: Any) -> str | None:
    if value is None:
        return None
    if isinstance(value, time):
        return value.strftime("%H:%M")
    text = str(value)
    return text[:5] if len(text) >= 5 else text


def _to_float(value: Any) -> float | None:
    if value is None:
        return None
    return float(value)


class BigQueryFlightRepository:
    """Read-only analytical repository over BigQuery flight_marts."""

    def __init__(self, client: bigquery.Client, project_id: str, marts_dataset: str = "flight_marts"):
        self._client = client
        self._project_id = project_id
        self._marts_dataset = marts_dataset

    def _table(self, name: str) -> str:
        return f"`{self._project_id}.{self._marts_dataset}.{name}`"

    def get_dashboard_metrics(self, search_names: list[str]) -> dict[str, DashboardMetrics]:
        """Fetch latest best price, all-time low, alert flags, and 30-day sparkline per search_name."""
        if not search_names:
            return {}

        query = f"""
        WITH daily_min AS (
          SELECT
            search_name,
            scraped_at_date,
            MIN(price) AS daily_min_price
          FROM {self._table("fct_flight_prices")}
          WHERE search_name IN UNNEST(@search_names)
          GROUP BY search_name, scraped_at_date
        ),
        ranked_days AS (
          SELECT
            search_name,
            scraped_at_date,
            daily_min_price,
            ROW_NUMBER() OVER (PARTITION BY search_name ORDER BY scraped_at_date DESC) AS rn
          FROM daily_min
        ),
        agg AS (
          SELECT
            search_name,
            MAX(scraped_at_date) AS latest_scraped_at_date,
            MIN(daily_min_price) AS all_time_low_price,
            ARRAY_AGG(
              IF(rn <= 30, STRUCT(CAST(scraped_at_date AS STRING) AS dt, CAST(daily_min_price AS FLOAT64) AS price), NULL)
              IGNORE NULLS
              ORDER BY scraped_at_date ASC
            ) AS sparkline
          FROM ranked_days
          GROUP BY search_name
        ),
        latest_price AS (
          SELECT
            search_name,
            daily_min_price AS current_best_price
          FROM ranked_days
          WHERE rn = 1
        )
        SELECT
          a.search_name,
          a.latest_scraped_at_date,
          lp.current_best_price,
          a.all_time_low_price,
          a.sparkline,
          COALESCE(m.is_new_historical_low, FALSE) AS is_new_historical_low,
          COALESCE(m.is_below_target, FALSE) AS is_below_target,
          COALESCE(m.alert_reason, 'NONE') AS alert_reason
        FROM agg a
        LEFT JOIN latest_price lp
          ON a.search_name = lp.search_name
        LEFT JOIN {self._table("mart_price_alerts")} m
          ON a.search_name = m.search_name
        """

        job_config = bigquery.QueryJobConfig(
            query_parameters=[
                bigquery.ArrayQueryParameter("search_names", "STRING", search_names)
            ]
        )
        rows = self._client.query(query, job_config=job_config).result()

        metrics_map: dict[str, DashboardMetrics] = {}
        for row in rows:
            raw_sparkline = row.get("sparkline") or []
            sparkline = [
                SparklinePoint(date=str(pt["dt"]), price=float(pt["price"]))
                for pt in raw_sparkline
            ]
            metrics_map[row["search_name"]] = DashboardMetrics(
                latest_scraped_at_date=_fmt_date(row.get("latest_scraped_at_date")),
                current_best_price=_to_float(row.get("current_best_price")),
                all_time_low_price=_to_float(row.get("all_time_low_price")),
                is_new_historical_low=bool(row.get("is_new_historical_low", False)),
                is_below_target=bool(row.get("is_below_target", False)),
                alert_reason=str(row.get("alert_reason") or "NONE"),
                sparkline=sparkline,
            )
        return metrics_map

    def get_price_history(self, search_name: str) -> list[PriceHistoryPoint]:
        """Return daily lowest price series enriched with the cheapest itinerary metadata for tooltips."""
        query = f"""
        SELECT
          f.scraped_at_date,
          f.price,
          f.currency,
          f.outbound_date,
          f.return_date,
          f.days_to_departure,
          d.airlines,
          d.origin_airport,
          d.destination_airport
        FROM {self._table("fct_flight_prices")} f
        LEFT JOIN {self._table("dim_flight_itinerary")} d
          ON f.flight_itinerary_key = d.flight_itinerary_key
        WHERE f.search_name = @search_name
        QUALIFY ROW_NUMBER() OVER (PARTITION BY f.scraped_at_date ORDER BY f.price ASC) = 1
        ORDER BY f.scraped_at_date ASC
        """
        job_config = bigquery.QueryJobConfig(
            query_parameters=[
                bigquery.ScalarQueryParameter("search_name", "STRING", search_name)
            ]
        )
        rows = self._client.query(query, job_config=job_config).result()

        return [
            PriceHistoryPoint(
                scraped_at_date=_fmt_date(row["scraped_at_date"]) or "",
                price=float(row["price"]),
                currency=str(row.get("currency") or "EUR"),
                airlines=row.get("airlines"),
                origin_airport=row.get("origin_airport"),
                destination_airport=row.get("destination_airport"),
                outbound_date=_fmt_date(row.get("outbound_date")),
                return_date=_fmt_date(row.get("return_date")),
                days_to_departure=(
                    int(row["days_to_departure"])
                    if row.get("days_to_departure") is not None
                    else None
                ),
            )
            for row in rows
        ]

    def get_itineraries(
        self,
        search_name: str,
        scraped_date: str | None = None,
        limit: int = 200,
    ) -> tuple[str | None, list[ItineraryRecord]]:
        """Return cheapest itineraries for a given scrape date (or the latest available date)."""
        query = f"""
        WITH target_date AS (
          SELECT
            COALESCE(
              SAFE.PARSE_DATE('%Y-%m-%d', @scraped_date),
              MAX(scraped_at_date)
            ) AS dt
          FROM {self._table("fct_flight_prices")}
          WHERE search_name = @search_name
        )
        SELECT
          f.flight_itinerary_key,
          f.scraped_at_date,
          d.origin_airport,
          d.destination_airport,
          f.outbound_date,
          f.return_date,
          d.airlines,
          f.trip_type,
          f.seat_class,
          d.outbound_departure_time,
          d.outbound_duration_mins,
          d.return_departure_time,
          d.return_duration_mins,
          f.price,
          f.currency
        FROM {self._table("fct_flight_prices")} f
        INNER JOIN target_date td
          ON f.scraped_at_date = td.dt
        LEFT JOIN {self._table("dim_flight_itinerary")} d
          ON f.flight_itinerary_key = d.flight_itinerary_key
        WHERE f.search_name = @search_name
        ORDER BY f.price ASC
        LIMIT @limit
        """
        job_config = bigquery.QueryJobConfig(
            query_parameters=[
                bigquery.ScalarQueryParameter("search_name", "STRING", search_name),
                bigquery.ScalarQueryParameter("scraped_date", "STRING", scraped_date),
                bigquery.ScalarQueryParameter("limit", "INT64", limit),
            ]
        )
        rows = list(self._client.query(query, job_config=job_config).result())
        resolved_date = _fmt_date(rows[0]["scraped_at_date"]) if rows else scraped_date

        records = [
            ItineraryRecord(
                flight_itinerary_key=str(row["flight_itinerary_key"]),
                scraped_at_date=_fmt_date(row["scraped_at_date"]) or "",
                origin_airport=row.get("origin_airport"),
                destination_airport=row.get("destination_airport"),
                outbound_date=_fmt_date(row.get("outbound_date")),
                return_date=_fmt_date(row.get("return_date")),
                airlines=row.get("airlines"),
                trip_type=row.get("trip_type"),
                seat_class=row.get("seat_class"),
                outbound_departure_time=_fmt_time(row.get("outbound_departure_time")),
                outbound_duration_mins=(
                    int(row["outbound_duration_mins"])
                    if row.get("outbound_duration_mins") is not None
                    else None
                ),
                return_departure_time=_fmt_time(row.get("return_departure_time")),
                return_duration_mins=(
                    int(row["return_duration_mins"])
                    if row.get("return_duration_mins") is not None
                    else None
                ),
                price=float(row["price"]),
                currency=str(row.get("currency") or "EUR"),
            )
            for row in rows
        ]
        return resolved_date, records
