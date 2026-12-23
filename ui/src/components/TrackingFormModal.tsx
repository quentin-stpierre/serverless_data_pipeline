import React, { useEffect, useState } from 'react';
import { X } from 'lucide-react';
import { LocationAutocomplete } from './LocationAutocomplete';
import { formatDate, parseDisplayDateToIso } from '../utils/dateFormat';
import type {
  SchedulePreset,
  SeatClass,
  TrackingCreateInput,
  TrackingDocument,
  TrackingUpdateInput,
  TripType,
} from '../types';

interface TrackingFormModalProps {
  open: boolean;
  onClose: () => void;
  defaultEmail: string;
  initialTracking?: TrackingDocument | null;
  onCreate: (payload: TrackingCreateInput) => Promise<void>;
  onUpdate: (searchName: string, payload: TrackingUpdateInput) => Promise<void>;
}

function slugify(text: string): string {
  return text
    .toLowerCase()
    .replace(/[^a-z0-9_-]+/g, '_')
    .replace(/^_+|_+$/g, '')
    .slice(0, 64);
}

export function TrackingFormModal({
  open,
  onClose,
  defaultEmail,
  initialTracking,
  onCreate,
  onUpdate,
}: TrackingFormModalProps) {
  const isEdit = Boolean(initialTracking);

  const [searchName, setSearchName] = useState('');
  const [origin, setOrigin] = useState('BRU');
  const [destination, setDestination] = useState('YUL');
  const [tripType, setTripType] = useState<TripType>('round-trip');
  const [startDate, setStartDate] = useState('03/09/2027');
  const [tripLength, setTripLength] = useState<number>(14);
  const [flexibilityWindow, setFlexibilityWindow] = useState<number>(2);
  const [targetPrice, setTargetPrice] = useState<string>('');
  const [currency, setCurrency] = useState('EUR');
  const [alertEmail, setAlertEmail] = useState(defaultEmail);
  const [seat, setSeat] = useState<SeatClass>('economy');
  const [adults, setAdults] = useState<number>(1);
  const [maxStops, setMaxStops] = useState<string>('');
  const [schedulePreset, setSchedulePreset] = useState<SchedulePreset>('daily');
  const [customCron, setCustomCron] = useState('0 8 * * *');
  const [showAdvancedSchedule, setShowAdvancedSchedule] = useState(false);

  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!open) return;
    setError(null);
    if (initialTracking) {
      setSearchName(initialTracking.search_name);
      setOrigin(initialTracking.origin);
      setDestination(initialTracking.destination);
      setTripType(initialTracking.trip_type);
      setStartDate(formatDate(initialTracking.start_date));
      setTripLength(initialTracking.trip_length ?? 14);
      setFlexibilityWindow(initialTracking.flexibility_window);
      setTargetPrice(
        initialTracking.target_price !== null ? String(initialTracking.target_price) : ''
      );
      setCurrency(initialTracking.currency);
      setAlertEmail(initialTracking.alert_email ?? defaultEmail);
      setSeat(initialTracking.seat);
      setAdults(initialTracking.adults);
      setMaxStops(initialTracking.max_stops !== null ? String(initialTracking.max_stops) : '');
      setSchedulePreset(initialTracking.schedule_preset);
      setCustomCron(initialTracking.custom_cron ?? '0 8 * * *');
      setShowAdvancedSchedule(initialTracking.schedule_preset === 'custom');
    } else {
      setSearchName('');
      setOrigin('BRU');
      setDestination('');
      setTripType('round-trip');
      setStartDate('01/09/2027');
      setTripLength(14);
      setFlexibilityWindow(2);
      setTargetPrice('');
      setCurrency('EUR');
      setAlertEmail(defaultEmail);
      setSeat('economy');
      setAdults(1);
      setMaxStops('');
      setSchedulePreset('daily');
      setCustomCron('0 8 * * *');
      setShowAdvancedSchedule(false);
    }
  }, [open, initialTracking, defaultEmail]);

  if (!open) return null;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setSubmitting(true);

    const parsedTarget = targetPrice.trim() === '' ? null : Number(targetPrice);
    const parsedStops = maxStops === '' ? null : Number(maxStops);
    const finalPreset: SchedulePreset = showAdvancedSchedule ? 'custom' : schedulePreset;

    const parsedStartDate = parseDisplayDateToIso(startDate);
    if (!parsedStartDate) {
      setError('Start Date must be a valid date in DD/MM/YYYY format (e.g. 03/09/2027).');
      setSubmitting(false);
      return;
    }

    try {
      if (isEdit && initialTracking) {
        const updatePayload: TrackingUpdateInput = {
          origin,
          destination,
          start_date: parsedStartDate,
          trip_type: tripType,
          trip_length: tripType === 'round-trip' ? tripLength : null,
          flexibility_window: flexibilityWindow,
          target_price: parsedTarget,
          alert_email: alertEmail.trim() || null,
          currency: currency.toUpperCase(),
          seat,
          adults,
          max_stops: parsedStops,
          schedule_preset: finalPreset,
          custom_cron: finalPreset === 'custom' ? customCron.trim() : null,
        };
        await onUpdate(initialTracking.search_name, updatePayload);
      } else {
        const createPayload: TrackingCreateInput = {
          search_name: slugify(searchName),
          origin,
          destination,
          start_date: parsedStartDate,
          trip_type: tripType,
          trip_length: tripType === 'round-trip' ? tripLength : null,
          flexibility_window: flexibilityWindow,
          target_price: parsedTarget,
          alert_email: alertEmail.trim() || null,
          currency: currency.toUpperCase(),
          seat,
          adults,
          max_stops: parsedStops,
          schedule_preset: finalPreset,
          custom_cron: finalPreset === 'custom' ? customCron.trim() : null,
        };
        await onCreate(createPayload);
      }
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to save tracking');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-end bg-slate-950/50 backdrop-blur-xs">
      <div className="w-full max-w-xl h-full overflow-y-auto bg-white dark:bg-slate-900 border-l border-slate-200 dark:border-slate-800 shadow-2xl p-6 flex flex-col">
        <div className="flex items-center justify-between pb-4 border-b border-slate-200 dark:border-slate-800">
          <div>
            <h2 className="text-lg font-semibold">
              {isEdit ? `Edit Tracking: ${initialTracking?.search_name}` : 'New Flight Price Tracking'}
            </h2>
            <p className="text-xs text-slate-500 dark:text-slate-400 mt-0.5">
              Configure route, flexible dates, alerts, and scraping schedule.
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close modal"
            className="p-1.5 rounded-lg hover:bg-slate-100 dark:hover:bg-slate-800"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="mt-5 space-y-6 flex-1">
          {error && (
            <div className="p-3 rounded-lg bg-red-50 dark:bg-red-950/50 border border-red-200 dark:border-red-800 text-sm text-red-700 dark:text-red-300">
              {error}
            </div>
          )}

          {/* Basics */}
          <section className="space-y-3">
            <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-500">
              Route &amp; Identifier
            </h3>
            <div>
              <label htmlFor="search-name" className="block text-sm font-medium mb-1">
                Tracking Name
              </label>
              <input
                id="search-name"
                type="text"
                required
                disabled={isEdit}
                value={searchName}
                onChange={(e) => setSearchName(e.target.value)}
                placeholder="e.g. canada_fall_2027"
                className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 disabled:opacity-60 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
              />
              {!isEdit && searchName && (
                <p className="text-xs text-slate-500 mt-1">
                  Stored key: <code className="font-mono">{slugify(searchName)}</code>
                </p>
              )}
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <LocationAutocomplete
                id="origin-input"
                label="Origin"
                value={origin}
                onChange={setOrigin}
              />
              <LocationAutocomplete
                id="destination-input"
                label="Destination"
                value={destination}
                onChange={setDestination}
              />
            </div>
          </section>

          {/* Dates & Trip */}
          <section className="space-y-3">
            <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-500">
              Dates &amp; Trip
            </h3>
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label htmlFor="trip-type" className="block text-sm font-medium mb-1">
                  Trip Type
                </label>
                <select
                  id="trip-type"
                  value={tripType}
                  onChange={(e) => setTripType(e.target.value as TripType)}
                  className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 px-3 py-2 text-sm"
                >
                  <option value="round-trip">Round-trip</option>
                  <option value="one-way">One-way</option>
                </select>
              </div>
              <div>
                <label htmlFor="start-date" className="block text-sm font-medium mb-1">
                  Start Date (DD/MM/YYYY)
                </label>
                <input
                  id="start-date"
                  type="text"
                  inputMode="numeric"
                  required
                  placeholder="DD/MM/YYYY"
                  value={startDate}
                  onChange={(e) => setStartDate(e.target.value)}
                  className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 px-3 py-2 text-sm font-mono"
                />
              </div>
            </div>

            <div className="grid grid-cols-2 gap-3">
              {tripType === 'round-trip' && (
                <div>
                  <label htmlFor="trip-length" className="block text-sm font-medium mb-1">
                    Trip Length (days)
                  </label>
                  <input
                    id="trip-length"
                    type="number"
                    min={1}
                    max={365}
                    required
                    value={tripLength}
                    onChange={(e) => setTripLength(Number(e.target.value))}
                    className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 px-3 py-2 text-sm"
                  />
                </div>
              )}
              <div>
                <label htmlFor="flexibility" className="block text-sm font-medium mb-1">
                  Flexibility Window (± days)
                </label>
                <input
                  id="flexibility"
                  type="number"
                  min={0}
                  max={7}
                  required
                  value={flexibilityWindow}
                  onChange={(e) => setFlexibilityWindow(Number(e.target.value))}
                  className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 px-3 py-2 text-sm"
                />
              </div>
            </div>
          </section>

          {/* Filters & Alerts */}
          <section className="space-y-3">
            <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-500">
              Filters &amp; Price Alerts
            </h3>
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label htmlFor="target-price" className="block text-sm font-medium mb-1">
                  Target Price (optional)
                </label>
                <input
                  id="target-price"
                  type="number"
                  min={0}
                  step="1"
                  value={targetPrice}
                  onChange={(e) => setTargetPrice(e.target.value)}
                  placeholder="e.g. 550"
                  className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 px-3 py-2 text-sm"
                />
              </div>
              <div>
                <label htmlFor="currency" className="block text-sm font-medium mb-1">
                  Currency
                </label>
                <input
                  id="currency"
                  type="text"
                  maxLength={3}
                  required
                  value={currency}
                  onChange={(e) => setCurrency(e.target.value.toUpperCase())}
                  className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 px-3 py-2 text-sm uppercase font-mono"
                />
              </div>
            </div>

            <div>
              <label htmlFor="alert-email" className="block text-sm font-medium mb-1">
                Alert Email
              </label>
              <input
                id="alert-email"
                type="email"
                value={alertEmail}
                onChange={(e) => setAlertEmail(e.target.value)}
                placeholder="name@example.com"
                className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 px-3 py-2 text-sm"
              />
            </div>

            <div className="grid grid-cols-3 gap-3">
              <div>
                <label htmlFor="seat-class" className="block text-sm font-medium mb-1">
                  Seat Class
                </label>
                <select
                  id="seat-class"
                  value={seat}
                  onChange={(e) => setSeat(e.target.value as SeatClass)}
                  className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 px-2.5 py-2 text-sm"
                >
                  <option value="economy">Economy</option>
                  <option value="premium-economy">Premium Economy</option>
                  <option value="business">Business</option>
                  <option value="first">First</option>
                </select>
              </div>
              <div>
                <label htmlFor="adults" className="block text-sm font-medium mb-1">
                  Adults
                </label>
                <input
                  id="adults"
                  type="number"
                  min={1}
                  max={9}
                  value={adults}
                  onChange={(e) => setAdults(Number(e.target.value))}
                  className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 px-3 py-2 text-sm"
                />
              </div>
              <div>
                <label htmlFor="max-stops" className="block text-sm font-medium mb-1">
                  Max Stops
                </label>
                <select
                  id="max-stops"
                  value={maxStops}
                  onChange={(e) => setMaxStops(e.target.value)}
                  className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 px-2.5 py-2 text-sm"
                >
                  <option value="">Any</option>
                  <option value="0">Nonstop (0)</option>
                  <option value="1">1 stop</option>
                  <option value="2">2 stops</option>
                </select>
              </div>
            </div>
          </section>

          {/* Schedule */}
          <section className="space-y-3">
            <div className="flex items-center justify-between">
              <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                Scraping Schedule (Europe/Brussels)
              </h3>
              <label className="inline-flex items-center gap-1.5 text-xs text-slate-600 dark:text-slate-400 cursor-pointer">
                <input
                  type="checkbox"
                  checked={showAdvancedSchedule}
                  onChange={(e) => setShowAdvancedSchedule(e.target.checked)}
                />
                Advanced cron
              </label>
            </div>

            {!showAdvancedSchedule ? (
              <select
                aria-label="Schedule Preset"
                value={schedulePreset === 'custom' ? 'daily' : schedulePreset}
                onChange={(e) => setSchedulePreset(e.target.value as SchedulePreset)}
                className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 px-3 py-2 text-sm"
              >
                <option value="daily">Daily at 08:00</option>
                <option value="every_2_days">Every 2 days at 08:00</option>
                <option value="every_3_days">Every 3 days at 08:00</option>
                <option value="weekly">Weekly at 08:00</option>
              </select>
            ) : (
              <div>
                <input
                  type="text"
                  value={customCron}
                  onChange={(e) => setCustomCron(e.target.value)}
                  placeholder="0 8 */2 * *"
                  className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 px-3 py-2 text-sm font-mono"
                />
                <p className="text-xs text-slate-500 mt-1">5-field cron expression evaluated in Europe/Brussels.</p>
              </div>
            )}
          </section>

          <div className="pt-4 border-t border-slate-200 dark:border-slate-800 flex items-center justify-end gap-2">
            <button
              type="button"
              onClick={onClose}
              className="px-4 py-2 rounded-lg border border-slate-300 dark:border-slate-700 text-sm font-medium hover:bg-slate-100 dark:hover:bg-slate-800 cursor-pointer"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={submitting}
              className="px-4 py-2 rounded-lg bg-blue-600 hover:bg-blue-700 disabled:opacity-50 text-white text-sm font-medium shadow-sm cursor-pointer"
            >
              {submitting ? 'Saving...' : isEdit ? 'Save Changes' : 'Create Tracking'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
