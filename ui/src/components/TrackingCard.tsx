import { Link } from 'react-router-dom';
import {
  ArrowRight,
  Calendar,
  Loader2,
  Pause,
  Pencil,
  Play,
  RefreshCw,
  Trash2,
  TrendingDown,
} from 'lucide-react';
import { Line, LineChart, ResponsiveContainer } from 'recharts';
import type { ActiveRunState } from '../hooks/useExecutionPoller';
import type { TrackingCard as TrackingCardType } from '../types';
import { formatDate } from '../utils/dateFormat';

interface TrackingCardProps {
  tracking: TrackingCardType;
  runState?: ActiveRunState;
  onRunNow: (searchName: string) => void;
  onTogglePause: (tracking: TrackingCardType) => void;
  onEdit: (tracking: TrackingCardType) => void;
  onDelete: (searchName: string) => void;
}

export function TrackingCard({
  tracking,
  runState,
  onRunNow,
  onTogglePause,
  onEdit,
  onDelete,
}: TrackingCardProps) {
  const { metrics } = tracking;
  const isRunning = runState?.state === 'STARTING' || runState?.state === 'ACTIVE';
  const isBelowTarget =
    tracking.target_price !== null &&
    metrics.current_best_price !== null &&
    metrics.current_best_price <= tracking.target_price;

  return (
    <div className="group rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 shadow-xs hover:shadow-md hover:border-blue-300 dark:hover:border-blue-700 transition-all flex flex-col">
      <Link
        to={`/trackings/${encodeURIComponent(tracking.search_name)}`}
        className="p-5 flex-1 block"
      >
        {/* Top Row */}
        <div className="flex items-start justify-between gap-2">
          <div>
            <div className="flex items-center gap-1.5 text-lg font-bold tracking-tight">
              <span>{tracking.origin}</span>
              <ArrowRight className="w-4 h-4 text-slate-400" />
              <span>{tracking.destination}</span>
            </div>
            <p className="text-xs font-mono text-slate-500 dark:text-slate-400 mt-0.5">
              {tracking.search_name}
            </p>
          </div>
          <span
            className={`px-2 py-0.5 rounded-full text-xs font-medium ${
              tracking.status === 'active'
                ? 'bg-emerald-100 text-emerald-700 dark:bg-emerald-900/40 dark:text-emerald-300'
                : 'bg-amber-100 text-amber-700 dark:bg-amber-900/40 dark:text-amber-300'
            }`}
          >
            {tracking.status === 'active' ? 'Active' : 'Paused'}
          </span>
        </div>

        {/* Dates */}
        <div className="mt-3 flex items-center gap-1.5 text-xs text-slate-600 dark:text-slate-400">
          <Calendar className="w-3.5 h-3.5 shrink-0" />
          <span>
            {formatDate(tracking.start_date)}
            {tracking.trip_type === 'round-trip' && tracking.trip_length
              ? ` · ${tracking.trip_length}d`
              : ' · One-way'}
            {tracking.flexibility_window > 0 ? ` (±${tracking.flexibility_window}d)` : ''}
          </span>
        </div>

        {/* Price + Sparkline */}
        <div className="mt-4 flex items-end justify-between gap-3">
          <div>
            <div className="text-xs text-slate-500 dark:text-slate-400">Current Best</div>
            <div className="text-2xl font-extrabold tracking-tight">
              {metrics.current_best_price !== null
                ? `${Math.round(metrics.current_best_price)} ${tracking.currency}`
                : '—'}
            </div>
            <div className="mt-1 flex flex-wrap items-center gap-1.5 text-xs">
              {tracking.target_price !== null && (
                <span
                  className={`px-1.5 py-0.5 rounded font-medium ${
                    isBelowTarget
                      ? 'bg-emerald-100 text-emerald-800 dark:bg-emerald-900/50 dark:text-emerald-300'
                      : 'bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-300'
                  }`}
                >
                  Target: {Math.round(tracking.target_price)} {tracking.currency}
                </span>
              )}
              {metrics.is_new_historical_low && (
                <span className="inline-flex items-center gap-0.5 px-1.5 py-0.5 rounded bg-violet-100 text-violet-700 dark:bg-violet-900/50 dark:text-violet-300 font-medium">
                  <TrendingDown className="w-3 h-3" />
                  All-Time Low
                </span>
              )}
            </div>
          </div>

          <div className="w-24 h-12 shrink-0">
            {metrics.sparkline.length > 1 ? (
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={metrics.sparkline}>
                  <Line
                    type="monotone"
                    dataKey="price"
                    stroke={isBelowTarget ? '#10b981' : '#3b82f6'}
                    strokeWidth={2}
                    dot={false}
                  />
                </LineChart>
              </ResponsiveContainer>
            ) : (
              <div className="h-full flex items-center justify-end text-[11px] text-slate-400">
                No trend yet
              </div>
            )}
          </div>
        </div>

        {/* Footer meta */}
        <div className="mt-4 pt-3 border-t border-slate-100 dark:border-slate-800 flex items-center justify-between text-xs text-slate-500 dark:text-slate-400">
          <span>
            All-time low:{' '}
            <strong className="text-slate-700 dark:text-slate-200">
              {metrics.all_time_low_price !== null
                ? `${Math.round(metrics.all_time_low_price)} ${tracking.currency}`
                : '—'}
            </strong>
          </span>
          <span>
            {metrics.latest_scraped_at_date
              ? `Scraped ${formatDate(metrics.latest_scraped_at_date)}`
              : 'Never scraped'}
          </span>
        </div>

        {runState && (
          <div
            className={`mt-2 px-2.5 py-1 rounded text-xs font-medium flex items-center gap-1.5 ${
              isRunning
                ? 'bg-blue-50 text-blue-700 dark:bg-blue-950/60 dark:text-blue-300'
                : runState.state === 'SUCCEEDED'
                ? 'bg-emerald-50 text-emerald-700 dark:bg-emerald-950/60 dark:text-emerald-300'
                : 'bg-red-50 text-red-700 dark:bg-red-950/60 dark:text-red-300'
            }`}
          >
            {isRunning && <Loader2 className="w-3 h-3 animate-spin" />}
            <span>
              Scrape: {runState.state}
              {runState.error ? ` — ${runState.error}` : ''}
            </span>
          </div>
        )}
      </Link>

      {/* Quick Actions */}
      <div className="px-4 py-2.5 border-t border-slate-100 dark:border-slate-800 bg-slate-50/70 dark:bg-slate-900/60 rounded-b-xl flex items-center justify-between gap-2">
        <button
          type="button"
          disabled={isRunning}
          onClick={() => onRunNow(tracking.search_name)}
          className="inline-flex items-center gap-1.5 text-xs font-medium text-blue-600 dark:text-blue-400 hover:text-blue-700 disabled:opacity-50 cursor-pointer"
        >
          {isRunning ? (
            <Loader2 className="w-3.5 h-3.5 animate-spin" />
          ) : (
            <RefreshCw className="w-3.5 h-3.5" />
          )}
          Run now
        </button>

        <div className="flex items-center gap-1">
          <button
            type="button"
            onClick={() => onTogglePause(tracking)}
            title={tracking.status === 'active' ? 'Pause tracking' : 'Resume tracking'}
            className="p-1.5 rounded hover:bg-slate-200 dark:hover:bg-slate-800 text-slate-600 dark:text-slate-400 cursor-pointer"
          >
            {tracking.status === 'active' ? (
              <Pause className="w-3.5 h-3.5" />
            ) : (
              <Play className="w-3.5 h-3.5" />
            )}
          </button>
          <button
            type="button"
            onClick={() => onEdit(tracking)}
            title="Edit tracking"
            className="p-1.5 rounded hover:bg-slate-200 dark:hover:bg-slate-800 text-slate-600 dark:text-slate-400 cursor-pointer"
          >
            <Pencil className="w-3.5 h-3.5" />
          </button>
          <button
            type="button"
            onClick={() => onDelete(tracking.search_name)}
            title="Delete tracking"
            className="p-1.5 rounded hover:bg-red-100 dark:hover:bg-red-950/60 text-slate-600 dark:text-slate-400 hover:text-red-600 cursor-pointer"
          >
            <Trash2 className="w-3.5 h-3.5" />
          </button>
        </div>
      </div>
    </div>
  );
}
