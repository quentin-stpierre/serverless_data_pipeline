import { useCallback, useEffect, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import {
  ArrowLeft,
  ArrowRight,
  Loader2,
  Pause,
  Pencil,
  Play,
  RefreshCw,
  Trash2,
} from 'lucide-react';
import { api } from '../api/client';
import { ItinerariesTable } from '../components/ItinerariesTable';
import { PriceHistoryChart } from '../components/PriceHistoryChart';
import type { ActiveRunState } from '../hooks/useExecutionPoller';
import type { ItineraryRecord, TrackingDetailResponse, TrackingDocument } from '../types';
import { formatDate } from '../utils/dateFormat';

interface TrackingDetailPageProps {
  runs: Record<string, ActiveRunState>;
  onRunNow: (searchName: string) => void;
  onEdit: (tracking: TrackingDocument) => void;
  onTogglePause: (tracking: TrackingDocument) => Promise<void>;
  onDelete: (searchName: string) => Promise<void>;
  refreshToken: number;
}

export function TrackingDetailPage({
  runs,
  onRunNow,
  onEdit,
  onTogglePause,
  onDelete,
  refreshToken,
}: TrackingDetailPageProps) {
  const { searchName } = useParams<{ searchName: string }>();
  const navigate = useNavigate();

  const [detail, setDetail] = useState<TrackingDetailResponse | null>(null);
  const [itineraries, setItineraries] = useState<ItineraryRecord[]>([]);
  const [itinerariesDate, setItinerariesDate] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadDetail = useCallback(async () => {
    if (!searchName) return;
    setLoading(true);
    setError(null);
    try {
      const res = await api.getTrackingDetail(searchName);
      setDetail(res);
      setItineraries(res.itineraries);
      setItinerariesDate(res.itineraries_date);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load tracking details');
    } finally {
      setLoading(false);
    }
  }, [searchName]);

  useEffect(() => {
    loadDetail();
  }, [loadDetail, refreshToken]);

  const handleSelectDate = async (date: string) => {
    if (!searchName) return;
    try {
      const rows = await api.getItinerariesByDate(searchName, date);
      setItineraries(rows);
      setItinerariesDate(date);
    } catch {
      // keep existing table on transient error
    }
  };

  if (loading) {
    return (
      <div className="space-y-4">
        <div className="h-24 rounded-xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 animate-pulse" />
        <div className="h-80 rounded-xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 animate-pulse" />
      </div>
    );
  }

  if (error || !detail) {
    return (
      <div className="space-y-4">
        <Link to="/" className="inline-flex items-center gap-1.5 text-sm text-blue-600 hover:underline">
          <ArrowLeft className="w-4 h-4" /> Back to Dashboard
        </Link>
        <div className="p-6 rounded-xl bg-red-50 dark:bg-red-950/50 border border-red-200 dark:border-red-800 text-sm text-red-700 dark:text-red-300">
          {error ?? 'Tracking not found'}
        </div>
      </div>
    );
  }

  const { tracking, metrics, days_to_departure, history } = detail;
  const runState = runs[tracking.search_name];
  const isRunning = runState?.state === 'STARTING' || runState?.state === 'ACTIVE';

  const targetDelta =
    tracking.target_price !== null && metrics.current_best_price !== null
      ? Math.round(metrics.current_best_price - tracking.target_price)
      : null;

  return (
    <div className="space-y-6">
      <Link
        to="/"
        className="inline-flex items-center gap-1.5 text-sm text-slate-600 dark:text-slate-400 hover:text-blue-600"
      >
        <ArrowLeft className="w-4 h-4" /> Back to Dashboard
      </Link>

      {/* Header */}
      <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5 flex flex-col lg:flex-row lg:items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-2 flex-wrap">
            <h1 className="text-2xl font-bold flex items-center gap-2">
              <span>{tracking.origin}</span>
              <ArrowRight className="w-5 h-5 text-slate-400" />
              <span>{tracking.destination}</span>
            </h1>
            <span className="font-mono text-xs px-2 py-0.5 rounded bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-300">
              {tracking.search_name}
            </span>
            <span
              className={`px-2 py-0.5 rounded-full text-xs font-medium ${
                tracking.status === 'active'
                  ? 'bg-emerald-100 text-emerald-700 dark:bg-emerald-900/40 dark:text-emerald-300'
                  : 'bg-amber-100 text-amber-700 dark:bg-amber-900/40 dark:text-amber-300'
              }`}
            >
              {tracking.status}
            </span>
          </div>

          <div className="mt-2 flex flex-wrap gap-2 text-xs text-slate-600 dark:text-slate-400">
            <span className="px-2 py-0.5 rounded bg-slate-100 dark:bg-slate-800">
              Start: {formatDate(tracking.start_date)} (±{tracking.flexibility_window}d)
            </span>
            <span className="px-2 py-0.5 rounded bg-slate-100 dark:bg-slate-800">
              {tracking.trip_type === 'round-trip'
                ? `Round-trip · ${tracking.trip_length}d`
                : 'One-way'}
            </span>
            <span className="px-2 py-0.5 rounded bg-slate-100 dark:bg-slate-800 capitalize">
              {tracking.seat} · {tracking.adults} adult{tracking.adults > 1 ? 's' : ''}
            </span>
            <span className="px-2 py-0.5 rounded bg-slate-100 dark:bg-slate-800">
              Stops: {tracking.max_stops === null ? 'Any' : tracking.max_stops === 0 ? 'Nonstop' : `≤${tracking.max_stops}`}
            </span>
            <span className="px-2 py-0.5 rounded bg-slate-100 dark:bg-slate-800">
              Schedule: {tracking.schedule_preset === 'custom' ? tracking.custom_cron : tracking.schedule_preset.replace(/_/g, ' ')}
            </span>
            {tracking.alert_email && (
              <span className="px-2 py-0.5 rounded bg-slate-100 dark:bg-slate-800">
                Alerts: {tracking.alert_email}
              </span>
            )}
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            disabled={isRunning}
            onClick={() => onRunNow(tracking.search_name)}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-blue-600 hover:bg-blue-700 disabled:opacity-50 text-white text-sm font-medium cursor-pointer"
          >
            {isRunning ? <Loader2 className="w-4 h-4 animate-spin" /> : <RefreshCw className="w-4 h-4" />}
            {isRunning ? `Running (${runState?.state})` : 'Run now'}
          </button>
          <button
            type="button"
            onClick={() => onTogglePause(tracking)}
            className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800 text-sm cursor-pointer"
          >
            {tracking.status === 'active' ? <Pause className="w-4 h-4" /> : <Play className="w-4 h-4" />}
            {tracking.status === 'active' ? 'Pause' : 'Resume'}
          </button>
          <button
            type="button"
            onClick={() => onEdit(tracking)}
            className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800 text-sm cursor-pointer"
          >
            <Pencil className="w-4 h-4" /> Edit
          </button>
          <button
            type="button"
            onClick={async () => {
              await onDelete(tracking.search_name);
              navigate('/');
            }}
            className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg border border-red-200 dark:border-red-900 text-red-600 hover:bg-red-50 dark:hover:bg-red-950/50 text-sm cursor-pointer"
          >
            <Trash2 className="w-4 h-4" /> Delete
          </button>
        </div>
      </div>

      {/* KPI Summary Strip */}
      <div className="grid grid-cols-2 lg:grid-cols-5 gap-4">
        <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-4">
          <div className="text-xs text-slate-500">Current Best</div>
          <div className="text-xl font-bold mt-1">
            {metrics.current_best_price !== null
              ? `${Math.round(metrics.current_best_price)} ${tracking.currency}`
              : '—'}
          </div>
        </div>
        <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-4">
          <div className="text-xs text-slate-500">All-Time Low</div>
          <div className="text-xl font-bold mt-1">
            {metrics.all_time_low_price !== null
              ? `${Math.round(metrics.all_time_low_price)} ${tracking.currency}`
              : '—'}
          </div>
        </div>
        <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-4">
          <div className="text-xs text-slate-500">Target Price</div>
          <div className="text-xl font-bold mt-1">
            {tracking.target_price !== null
              ? `${Math.round(tracking.target_price)} ${tracking.currency}`
              : 'Not set'}
          </div>
          {targetDelta !== null && (
            <div
              className={`text-xs mt-0.5 font-medium ${
                targetDelta <= 0 ? 'text-emerald-600' : 'text-slate-500'
              }`}
            >
              {targetDelta <= 0 ? `${Math.abs(targetDelta)} below target` : `+${targetDelta} above target`}
            </div>
          )}
        </div>
        <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-4">
          <div className="text-xs text-slate-500">Days to Departure</div>
          <div className="text-xl font-bold mt-1">
            {days_to_departure !== null ? `${days_to_departure}d` : '—'}
          </div>
        </div>
        <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-4 col-span-2 lg:col-span-1">
          <div className="text-xs text-slate-500">Last Scraped</div>
          <div className="text-xl font-bold mt-1">
            {metrics.latest_scraped_at_date ? formatDate(metrics.latest_scraped_at_date) : 'Never'}
          </div>
        </div>
      </div>

      {/* Historical Lowest Price Chart */}
      <PriceHistoryChart
        history={history}
        targetPrice={tracking.target_price}
        currency={tracking.currency}
        onSelectDate={handleSelectDate}
        onRunNow={() => onRunNow(tracking.search_name)}
      />

      {/* Sortable Cheapest Itineraries Table */}
      <ItinerariesTable itineraries={itineraries} scrapedDate={itinerariesDate} />
    </div>
  );
}
