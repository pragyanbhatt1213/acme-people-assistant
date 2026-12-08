import '@testing-library/jest-dom/vitest';
import { cleanup, render, screen } from '@testing-library/react';
import { afterEach, describe, expect, it } from 'vitest';
import { BalanceCard } from './BalanceCard';

afterEach(cleanup);

describe('BalanceCard', () => {
  it('displays zero remaining balance explicitly as "0 days left"', () => {
    render(
      <BalanceCard
        data={{
          year: 2026,
          items: [
            {
              leave_type: 'Annual',
              allocated: 18,
              used: 18,
              remaining: 0,
              pending: 0,
            },
            {
              leave_type: 'Sick',
              allocated: 10,
              used: 9,
              remaining: 1,
              pending: 2,
            },
          ],
          totals: {
            allocated: 28,
            used: 27,
            remaining: 1,
          },
          totals_complete: true,
          unavailable_types: [],
        }}
      />,
    );

    expect(screen.getByText('Leave Balance · 2026')).toBeInTheDocument();
    expect(screen.getByText('0 days left')).toBeInTheDocument();
    expect(screen.getByText('1 day left')).toBeInTheDocument();
    expect(screen.getByText('2 pending')).toBeInTheDocument();
    expect(screen.getByText('Total remaining: 1 day')).toBeInTheDocument();
  });

  it('hides totals when null and lists unavailable types without rendering them as 0', () => {
    render(
      <BalanceCard
        data={{
          year: 2026,
          items: [
            {
              leave_type: 'Annual',
              allocated: 18,
              used: 4,
              remaining: 14,
              pending: 0,
            },
          ],
          totals: null,
          totals_complete: false,
          unavailable_types: ['Casual'],
        }}
      />,
    );

    expect(screen.queryByText(/Total remaining:/)).not.toBeInTheDocument();
    expect(screen.getByText('Balance unavailable: Casual')).toBeInTheDocument();
    expect(screen.queryByText('0 days left')).not.toBeInTheDocument();
  });

  it('shows an empty-state message when items are empty', () => {
    render(
      <BalanceCard
        data={{
          year: 2026,
          items: [],
          totals: null,
          totals_complete: true,
          unavailable_types: [],
        }}
      />,
    );

    expect(screen.getByText('No balance records found.')).toBeInTheDocument();
  });
});
