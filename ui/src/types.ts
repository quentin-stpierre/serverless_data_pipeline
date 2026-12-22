export type TripType = 'round-trip' | 'one-way';
export type SeatClass = 'economy' | 'premium-economy' | 'business' | 'first';
export type TrackingStatus = 'active' | 'paused' | 'archived';
export type SchedulePreset = 'daily' | 'every_2_days' | 'every_3_days' | 'weekly' | 'custom';

export interface UserInfo {
  email: string;
  is_admin: boolean;
}

export interface LocationOption {
  code: string;
  name: string;
  subtitle: string;
  location_type: 'AIRPORT' | 'METRO' | 'COUNTRY';
}

export interface SparklinePoint {
  date: string;
  price: number;
}

export interface DashboardMetrics {
  latest_scraped_at_date: string | null;
  current_best_price: number | null;
  all_time_low_price: number | null;
  is_new_historical_low: boolean;
  is_below_target: boolean;
  alert_reason: string;
  sparkline: SparklinePoint[];
}

export interface TrackingDocument {
  search_name: string;
  owner_email: string;
  status: TrackingStatus;
  origin: string;
  destination: string;
  start_date: string;
  trip_type: TripType;
  trip_length: number | null;
  flexibility_window: number;
  target_price: number | null;
  alert_email: string | null;
  currency: string;
  seat: SeatClass;
  adults: number;
  max_stops: number | null;
  schedule_preset: SchedulePreset;
  custom_cron: string | null;
  created_at: string;
  updated_at: string;
  last_triggered_at: string | null;
  last_execution_name: string | null;
  last_execution_status: string | null;
}

export interface TrackingCard extends TrackingDocument {
  metrics: DashboardMetrics;
}

export interface TrackingCreateInput {
  search_name: string;
  origin: string;
  destination: string;
  start_date: string;
  trip_type: TripType;
  trip_length: number | null;
  flexibility_window: number;
  target_price: number | null;
  alert_email: string | null;
  currency: string;
  seat: SeatClass;
  adults: number;
  max_stops: number | null;
  schedule_preset: SchedulePreset;
  custom_cron: string | null;
}

export type TrackingUpdateInput = Partial<Omit<TrackingCreateInput, 'search_name'>> & {
  status?: 'active' | 'paused';
};

export interface PriceHistoryPoint {
  scraped_at_date: string;
  price: number;
  currency: string;
  airlines: string | null;
  origin_airport: string | null;
  destination_airport: string | null;
  outbound_date: string | null;
  return_date: string | null;
  days_to_departure: number | null;
}

export interface ItineraryRecord {
  flight_itinerary_key: string;
  scraped_at_date: string;
  origin_airport: string | null;
  destination_airport: string | null;
  outbound_date: string | null;
  return_date: string | null;
  airlines: string | null;
  trip_type: string | null;
  seat_class: string | null;
  outbound_departure_time: string | null;
  outbound_duration_mins: number | null;
  return_departure_time: string | null;
  return_duration_mins: number | null;
  price: number;
  currency: string;
}

export interface TrackingDetailResponse {
  tracking: TrackingDocument;
  metrics: DashboardMetrics;
  days_to_departure: number | null;
  history: PriceHistoryPoint[];
  itineraries: ItineraryRecord[];
  itineraries_date: string | null;
}

export interface ExecutionTriggerResponse {
  execution_id: string;
  execution_name: string;
  state: string;
  search_name: string;
}

export interface ExecutionStatusResponse {
  execution_id: string;
  execution_name: string;
  state: string;
  error: string | null;
  start_time: string | null;
  end_time: string | null;
}
