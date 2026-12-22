import { useMemo, useState } from 'react';
import { ArrowUpDown } from 'lucide-react';
import type { ItineraryRecord } from '../types';

interface ItinerariesTableProps {
  itineraries: ItineraryRecord[];
  scrapedDate: string | null;
}

type SortKey = 'price' | 'outbound_date' | 'outbound_duration_mins' | 'airlines';

function formatDuration(mins: number | null): string {
  if (mins === null || mins === undefined) return '—';
  const h = Math.floor(mins / 60);
  const m = mins % 60;
  return `${h}h ${m}m`;
}

export function ItinerariesTable({ itineraries, scrapedDate }: ItinerariesTableProps) {
  const [sortKey, setSortKey] = useState<SortKey>('price');
  const [sortAsc, setSortAsc] = useState(true);

  const toggleSort = (key: SortKey) => {
    if (sortKey === key) {
      setSortAsc((prev) => !prev);
    } else {
      setSortKey(key);
      setSortAsc(true);
    }
  };

  const sorted = useMemo(() => {
    const copy = [...itineraries];
    copy.sort((a, b) => {
      const av = a[sortKey] ?? '';
      const bv = b[sortKey] ?? '';
      if (typeof av === 'number' && typeof bv === 'number') {
        return sortAsc ? av - bv : bv - av;
      }
      return sortAsc
        ? String(av).localeCompare(String(bv))
        : String(bv).localeCompare(String(av));
    });
    return copy;
  }, [itineraries, sortKey, sortAsc]);

  return (
    <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 overflow-hidden">
      <div className="px-5 py-4 border-b border-slate-200 dark:border-slate-800 flex items-center justify-between">
        <div>
          <h2 className="text-base font-semibold">Cheapest Itineraries</h2>
          <p className="text-xs text-slate-500 dark:text-slate-400">
            {scrapedDate ? `Recorded on ${scrapedDate}` : 'Latest available scrape'} ·{' '}
            {itineraries.length} option{itineraries.length === 1 ? '' : 's'}
          </p>
        </div>
      </div>

      {sorted.length === 0 ? (
        <div className="p-8 text-center text-sm text-slate-500">
          No itinerary records available for this date.
        </div>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-sm text-left">
            <thead className="bg-slate-50 dark:bg-slate-800/60 text-xs uppercase text-slate-500 dark:text-slate-400">
              <tr>
                <th className="px-4 py-3">
                  <button
                    type="button"
                    onClick={() => toggleSort('price')}
                    className="inline-flex items-center gap-1 font-semibold cursor-pointer"
                  >
                    Price <ArrowUpDown className="w-3 h-3" />
                  </button>
                </th>
                <th className="px-4 py-3">Route</th>
                <th className="px-4 py-3">
                  <button
                    type="button"
                    onClick={() => toggleSort('airlines')}
                    className="inline-flex items-center gap-1 font-semibold cursor-pointer"
                  >
                    Airlines <ArrowUpDown className="w-3 h-3" />
                  </button>
                </th>
                <th className="px-4 py-3">
                  <button
                    type="button"
                    onClick={() => toggleSort('outbound_date')}
                    className="inline-flex items-center gap-1 font-semibold cursor-pointer"
                  >
                    Outbound <ArrowUpDown className="w-3 h-3" />
                  </button>
                </th>
                <th className="px-4 py-3">
                  <button
                    type="button"
                    onClick={() => toggleSort('outbound_duration_mins')}
                    className="inline-flex items-center gap-1 font-semibold cursor-pointer"
                  >
                    Duration <ArrowUpDown className="w-3 h-3" />
                  </button>
                </th>
                <th className="px-4 py-3">Return</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
              {sorted.map((item) => (
                <tr
                  key={item.flight_itinerary_key}
                  className="hover:bg-slate-50 dark:hover:bg-slate-800/40"
                >
                  <td className="px-4 py-3 font-bold whitespace-nowrap">
                    {Math.round(item.price)} {item.currency}
                  </td>
                  <td className="px-4 py-3 font-mono text-xs whitespace-nowrap">
                    {item.origin_airport ?? '—'} → {item.destination_airport ?? '—'}
                  </td>
                  <td className="px-4 py-3">{item.airlines ?? '—'}</td>
                  <td className="px-4 py-3 whitespace-nowrap">
                    <div>{item.outbound_date ?? '—'}</div>
                    {item.outbound_departure_time && (
                      <div className="text-xs text-slate-500">
                        Departs {item.outbound_departure_time}
                      </div>
                    )}
                  </td>
                  <td className="px-4 py-3 whitespace-nowrap">
                    {formatDuration(item.outbound_duration_mins)}
                  </td>
                  <td className="px-4 py-3 whitespace-nowrap">
                    {item.return_date ? (
                      <>
                        <div>{item.return_date}</div>
                        <div className="text-xs text-slate-500">
                          {item.return_departure_time
                            ? `${item.return_departure_time} · `
                            : ''}
                          {formatDuration(item.return_duration_mins)}
                        </div>
                      </>
                    ) : (
                      <span className="text-slate-400">One-way</span>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
