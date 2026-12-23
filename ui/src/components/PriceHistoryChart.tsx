import {
  CartesianGrid,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { RefreshCw } from 'lucide-react';
import type { PriceHistoryPoint } from '../types';
import { formatDate } from '../utils/dateFormat';

interface PriceHistoryChartProps {
  history: PriceHistoryPoint[];
  targetPrice: number | null;
  currency: string;
  onSelectDate?: (date: string) => void;
  onRunNow?: () => void;
}

interface TooltipPayloadItem {
  payload: PriceHistoryPoint;
}

function CustomTooltip({
  active,
  payload,
}: {
  active?: boolean;
  payload?: TooltipPayloadItem[];
}) {
  if (!active || !payload || payload.length === 0) return null;
  const pt = payload[0].payload;
  return (
    <div className="rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 p-3 shadow-lg text-xs space-y-1">
      <div className="font-semibold text-slate-900 dark:text-slate-100">
        Scraped: {formatDate(pt.scraped_at_date)}
      </div>
      <div className="text-base font-bold text-blue-600 dark:text-blue-400">
        {Math.round(pt.price)} {pt.currency}
      </div>
      {pt.airlines && (
        <div className="text-slate-600 dark:text-slate-300">Airlines: {pt.airlines}</div>
      )}
      {pt.origin_airport && pt.destination_airport && (
        <div className="text-slate-600 dark:text-slate-300">
          Route: {pt.origin_airport} → {pt.destination_airport}
        </div>
      )}
      {pt.outbound_date && (
        <div className="text-slate-500 dark:text-slate-400">
          Dates: {formatDate(pt.outbound_date)}
          {pt.return_date ? ` → ${formatDate(pt.return_date)}` : ' (one-way)'}
        </div>
      )}
    </div>
  );
}

export function PriceHistoryChart({
  history,
  targetPrice,
  currency,
  onSelectDate,
  onRunNow,
}: PriceHistoryChartProps) {
  if (history.length === 0) {
    return (
      <div className="rounded-xl border border-dashed border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 p-10 text-center">
        <p className="text-sm font-medium text-slate-700 dark:text-slate-300">
          No historical prices recorded yet.
        </p>
        <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">
          Trigger an on-demand scrape or wait for the next scheduled run.
        </p>
        {onRunNow && (
          <button
            type="button"
            onClick={onRunNow}
            className="mt-4 inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-blue-600 hover:bg-blue-700 text-white text-sm font-medium cursor-pointer"
          >
            <RefreshCw className="w-4 h-4" />
            Run First Scrape Now
          </button>
        )}
      </div>
    );
  }

  return (
    <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5">
      <div className="flex items-center justify-between mb-4">
        <div>
          <h2 className="text-base font-semibold">Historical Lowest Price</h2>
          <p className="text-xs text-slate-500 dark:text-slate-400">
            Daily minimum price ({currency}). Click a point to inspect that day&apos;s itineraries.
          </p>
        </div>
        {targetPrice !== null && (
          <span className="text-xs px-2.5 py-1 rounded-full bg-emerald-50 dark:bg-emerald-950/50 text-emerald-700 dark:text-emerald-300 border border-emerald-200 dark:border-emerald-800 font-medium">
            Target: {Math.round(targetPrice)} {currency}
          </span>
        )}
      </div>

      <div className="w-full h-80">
        <ResponsiveContainer width="100%" height="100%">
          <LineChart
            data={history}
            margin={{ top: 10, right: 20, left: 0, bottom: 5 }}
            onClick={(state) => {
              const label = state?.activeLabel;
              if (label && onSelectDate) {
                onSelectDate(String(label));
              }
            }}
          >
            <CartesianGrid strokeDasharray="3 3" stroke="#94a3b8" opacity={0.2} />
            <XAxis
              dataKey="scraped_at_date"
              tick={{ fontSize: 12 }}
              tickFormatter={(v) => formatDate(String(v))}
            />
            <YAxis
              tick={{ fontSize: 12 }}
              domain={['auto', 'auto']}
              tickFormatter={(v) => `${v}`}
            />
            <Tooltip content={<CustomTooltip />} />
            {targetPrice !== null && (
              <ReferenceLine
                y={targetPrice}
                stroke="#10b981"
                strokeDasharray="6 4"
                strokeWidth={2}
              />
            )}
            <Line
              type="monotone"
              dataKey="price"
              stroke="#2563eb"
              strokeWidth={2.5}
              dot={{ r: 3.5 }}
              activeDot={{ r: 6, cursor: 'pointer' }}
            />
          </LineChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}
