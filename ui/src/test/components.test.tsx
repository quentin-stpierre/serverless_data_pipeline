import { fireEvent, render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { describe, expect, it, vi } from 'vitest';
import { PriceHistoryChart } from '../components/PriceHistoryChart';
import { TrackingCard } from '../components/TrackingCard';
import { TrackingFormModal } from '../components/TrackingFormModal';
import type { TrackingCard as TrackingCardType } from '../types';

const sampleCard: TrackingCardType = {
  search_name: 'canada',
  owner_email: 'quentin.st-pierre@devoteam.com',
  status: 'active',
  origin: 'BRU',
  destination: 'YUL',
  start_date: '2027-09-03',
  trip_type: 'round-trip',
  trip_length: 24,
  flexibility_window: 2,
  target_price: 550,
  alert_email: 'quentin.st-pierre@devoteam.com',
  currency: 'EUR',
  seat: 'economy',
  adults: 1,
  max_stops: 0,
  schedule_preset: 'daily',
  custom_cron: null,
  created_at: '2026-12-22T00:00:00Z',
  updated_at: '2026-12-22T00:00:00Z',
  last_triggered_at: null,
  last_execution_name: null,
  last_execution_status: null,
  metrics: {
    latest_scraped_at_date: '2026-12-22',
    current_best_price: 520,
    all_time_low_price: 510,
    is_new_historical_low: false,
    is_below_target: true,
    alert_reason: 'BELOW_TARGET_PRICE',
    sparkline: [
      { date: '2026-12-20', price: 540 },
      { date: '2026-12-22', price: 520 },
    ],
  },
};

describe('Flight Price Tracker UI components', () => {
  it('renders TrackingCard with route, current best price, target badge, and triggers Run now', () => {
    const onRunNow = vi.fn();
    render(
      <MemoryRouter>
        <TrackingCard
          tracking={sampleCard}
          onRunNow={onRunNow}
          onTogglePause={vi.fn()}
          onEdit={vi.fn()}
          onDelete={vi.fn()}
        />
      </MemoryRouter>
    );

    expect(screen.getByText('BRU')).toBeInTheDocument();
    expect(screen.getByText('YUL')).toBeInTheDocument();
    expect(screen.getByText('520 EUR')).toBeInTheDocument();
    expect(screen.getByText('Target: 550 EUR')).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: /run now/i }));
    expect(onRunNow).toHaveBeenCalledWith('canada');
  });

  it('hides trip_length in TrackingFormModal when switching to one-way', () => {
    render(
      <TrackingFormModal
        open={true}
        onClose={vi.fn()}
        defaultEmail="quentin.st-pierre@devoteam.com"
        onCreate={vi.fn()}
        onUpdate={vi.fn()}
      />
    );

    expect(screen.getByLabelText(/trip length/i)).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText(/trip type/i), { target: { value: 'one-way' } });
    expect(screen.queryByLabelText(/trip length/i)).not.toBeInTheDocument();
  });

  it('renders empty state with Run First Scrape button when PriceHistoryChart has no data', () => {
    const onRunNow = vi.fn();
    render(
      <PriceHistoryChart
        history={[]}
        targetPrice={550}
        currency="EUR"
        onRunNow={onRunNow}
      />
    );

    expect(screen.getByText(/no historical prices recorded yet/i)).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: /run first scrape now/i }));
    expect(onRunNow).toHaveBeenCalledOnce();
  });
});
