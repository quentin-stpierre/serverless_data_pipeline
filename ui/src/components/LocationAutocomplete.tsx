import { useEffect, useRef, useState } from 'react';
import { Globe, MapPin, PlaneTakeoff } from 'lucide-react';
import { api } from '../api/client';
import type { LocationOption } from '../types';

interface LocationAutocompleteProps {
  id: string;
  label: string;
  value: string;
  onChange: (code: string) => void;
  placeholder?: string;
}

export function LocationAutocomplete({
  id,
  label,
  value,
  onChange,
  placeholder = 'Search city, airport, or country (e.g. BRU, Poland)...',
}: LocationAutocompleteProps) {
  const [query, setQuery] = useState(value);
  const [options, setOptions] = useState<LocationOption[]>([]);
  const [open, setOpen] = useState(false);
  const [loading, setLoading] = useState(false);
  const containerRef = useRef<HTMLDivElement>(null);
  const isTypingRef = useRef(false);

  useEffect(() => {
    if (!isTypingRef.current) {
      setQuery(value);
    }
    isTypingRef.current = false;
  }, [value]);

  useEffect(() => {
    if (!open) return;
    const handle = window.setTimeout(async () => {
      setLoading(true);
      try {
        const res = await api.searchLocations(query, 12);
        setOptions(res);
      } catch {
        setOptions([]);
      } finally {
        setLoading(false);
      }
    }, 180);
    return () => window.clearTimeout(handle);
  }, [query, open]);

  useEffect(() => {
    function handleOutside(e: MouseEvent) {
      if (containerRef.current && !containerRef.current.contains(e.target as Node)) {
        setOpen(false);
      }
    }
    document.addEventListener('mousedown', handleOutside);
    return () => document.removeEventListener('mousedown', handleOutside);
  }, []);

  const badgeIcon = (type: LocationOption['location_type']) => {
    if (type === 'COUNTRY') return <Globe className="w-3.5 h-3.5 text-emerald-500" />;
    if (type === 'METRO') return <MapPin className="w-3.5 h-3.5 text-violet-500" />;
    return <PlaneTakeoff className="w-3.5 h-3.5 text-blue-500" />;
  };

  return (
    <div ref={containerRef} className="relative">
      <label htmlFor={id} className="block text-sm font-medium text-slate-700 dark:text-slate-300 mb-1">
        {label}
      </label>
      <div className="relative">
        <input
          id={id}
          type="text"
          value={query}
          onFocus={() => setOpen(true)}
          onChange={(e) => {
            const next = e.target.value;
            setQuery(next);
            setOpen(true);
            if (/^[A-Za-z]{2,3}$/.test(next.trim())) {
              isTypingRef.current = true;
              onChange(next.trim().toUpperCase());
            }
          }}
          placeholder={placeholder}
          autoComplete="off"
          className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
        />
        {value && (
          <span className="absolute right-2.5 top-1/2 -translate-y-1/2 px-1.5 py-0.5 text-xs font-mono font-semibold rounded bg-blue-100 dark:bg-blue-900/60 text-blue-700 dark:text-blue-300">
            {value}
          </span>
        )}
      </div>

      {open && (
        <div className="absolute z-40 mt-1 w-full max-h-60 overflow-y-auto rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 shadow-lg">
          {loading ? (
            <div className="px-3 py-2 text-xs text-slate-500">Searching locations...</div>
          ) : options.length === 0 ? (
            <div className="px-3 py-2 text-xs text-slate-500">No matching airports, metros, or countries</div>
          ) : (
            options.map((opt) => (
              <button
                key={`${opt.location_type}-${opt.code}`}
                type="button"
                onClick={() => {
                  onChange(opt.code);
                  setQuery(opt.code);
                  setOpen(false);
                }}
                className="w-full text-left px-3 py-2 hover:bg-slate-100 dark:hover:bg-slate-800 flex items-center justify-between gap-2 transition-colors cursor-pointer"
              >
                <div className="flex items-center gap-2 min-w-0">
                  {badgeIcon(opt.location_type)}
                  <div className="min-w-0">
                    <div className="text-sm font-medium truncate">{opt.name}</div>
                    <div className="text-xs text-slate-500 dark:text-slate-400 truncate">
                      {opt.subtitle}
                    </div>
                  </div>
                </div>
                <span className="shrink-0 font-mono text-xs font-semibold px-1.5 py-0.5 rounded bg-slate-100 dark:bg-slate-800">
                  {opt.code}
                </span>
              </button>
            ))
          )}
        </div>
      )}
    </div>
  );
}
