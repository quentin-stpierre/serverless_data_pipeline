import { useMemo, useState } from 'react';
import { Plane, Plus, Search } from 'lucide-react';
import { TrackingCard } from '../components/TrackingCard';
import type { ActiveRunState } from '../hooks/useExecutionPoller';
import type { TrackingCard as TrackingCardType, UserInfo } from '../types';

interface DashboardPageProps {
  user: UserInfo | null;
  trackings: TrackingCardType[];
  loading: boolean;
  error: string | null;
  runs: Record<string, ActiveRunState>;
  onNewTracking: () => void;
  onRunNow: (searchName: string) => void;
  onTogglePause: (tracking: TrackingCardType) => void;
  onEdit: (tracking: TrackingCardType) => void;
  onDelete: (searchName: string) => void;
}

type StatusTab = 'all' | 'active' | 'paused';
type SortOption = 'price_asc' | 'start_date' | 'last_scraped' | 'name';

export function DashboardPage({
  user,
  trackings,
  loading,
  error,
  runs,
  onNewTracking,
  onRunNow,
  onTogglePause,
  onEdit,
  onDelete,
}: DashboardPageProps) {
  const [statusTab, setStatusTab] = useState<StatusTab>('all');
  const [searchQuery, setSearchQuery] = useState('');
  const [sortBy, setSortBy] = useState<SortOption>('price_asc');
  const [ownerFilter, setOwnerFilter] = useState<string>('all');

  const owners = useMemo(() => {
    const set = new Set(trackings.map((t) => t.owner_email));
    return Array.from(set).sort();
  }, [trackings]);

  const filtered = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    const list = trackings.filter((t) => {
      if (statusTab !== 'all' && t.status !== statusTab) return false;
      if (user?.is_admin && ownerFilter !== 'all' && t.owner_email !== ownerFilter) return false;
      if (!q) return true;
      return (
        t.search_name.toLowerCase().includes(q) ||
        t.origin.toLowerCase().includes(q) ||
        t.destination.toLowerCase().includes(q)
      );
    });

    list.sort((a, b) => {
      if (sortBy === 'price_asc') {
        const pa = a.metrics.current_best_price ?? Number.POSITIVE_INFINITY;
        const pb = b.metrics.current_best_price ?? Number.POSITIVE_INFINITY;
        return pa - pb;
      }
      if (sortBy === 'start_date') {
        return a.start_date.localeCompare(b.start_date);
      }
      if (sortBy === 'last_scraped') {
        return (b.metrics.latest_scraped_at_date ?? '').localeCompare(
          a.metrics.latest_scraped_at_date ?? ''
        );
      }
      return a.search_name.localeCompare(b.search_name);
    });
    return list;
  }, [trackings, statusTab, searchQuery, sortBy, ownerFilter, user?.is_admin]);

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Tracked Flights</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400 mt-1">
            Overview of your active flight destinations and latest recorded prices.
          </p>
        </div>

        {/* Status Tabs */}
        <div className="inline-flex rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-1 self-start">
          {(['all', 'active', 'paused'] as StatusTab[]).map((tab) => (
            <button
              key={tab}
              type="button"
              onClick={() => setStatusTab(tab)}
              className={`px-3 py-1.5 rounded-md text-xs font-medium capitalize transition-colors cursor-pointer ${
                statusTab === tab
                  ? 'bg-blue-600 text-white'
                  : 'text-slate-600 dark:text-slate-400 hover:text-slate-900 dark:hover:text-slate-100'
              }`}
            >
              {tab}
            </button>
          ))}
        </div>
      </div>

      {/* Filter & Sort Controls */}
      <div className="flex flex-col sm:flex-row gap-3">
        <div className="relative flex-1">
          <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
          <input
            type="text"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            placeholder="Filter by tracking name, origin, or destination..."
            className="w-full pl-9 pr-3 py-2 rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
          />
        </div>

        {user?.is_admin && owners.length > 1 && (
          <select
            aria-label="Filter by owner"
            value={ownerFilter}
            onChange={(e) => setOwnerFilter(e.target.value)}
            className="rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 px-3 py-2 text-sm"
          >
            <option value="all">All owners</option>
            {owners.map((o) => (
              <option key={o} value={o}>
                {o}
              </option>
            ))}
          </select>
        )}

        <select
          aria-label="Sort trackings"
          value={sortBy}
          onChange={(e) => setSortBy(e.target.value as SortOption)}
          className="rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 px-3 py-2 text-sm"
        >
          <option value="price_asc">Sort: Lowest Price</option>
          <option value="start_date">Sort: Start Date</option>
          <option value="last_scraped">Sort: Last Scraped</option>
          <option value="name">Sort: Name</option>
        </select>
      </div>

      {error && (
        <div className="p-4 rounded-xl bg-red-50 dark:bg-red-950/50 border border-red-200 dark:border-red-800 text-sm text-red-700 dark:text-red-300">
          {error}
        </div>
      )}

      {loading ? (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
          {[1, 2, 3].map((n) => (
            <div
              key={n}
              className="h-60 rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 animate-pulse"
            />
          ))}
        </div>
      ) : filtered.length === 0 ? (
        <div className="rounded-xl border border-dashed border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 p-12 text-center">
          <Plane className="w-10 h-10 text-slate-400 mx-auto mb-3" />
          <h2 className="text-base font-semibold">No flight trackings found</h2>
          <p className="text-sm text-slate-500 dark:text-slate-400 mt-1">
            Start tracking a route to monitor historical prices and receive low-price email alerts.
          </p>
          <button
            type="button"
            onClick={onNewTracking}
            className="mt-4 inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-blue-600 hover:bg-blue-700 text-white text-sm font-medium cursor-pointer"
          >
            <Plus className="w-4 h-4" />
            Add Flight Tracking
          </button>
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
          {filtered.map((tracking) => (
            <TrackingCard
              key={tracking.search_name}
              tracking={tracking}
              runState={runs[tracking.search_name]}
              onRunNow={onRunNow}
              onTogglePause={onTogglePause}
              onEdit={onEdit}
              onDelete={onDelete}
            />
          ))}
        </div>
      )}
    </div>
  );
}
