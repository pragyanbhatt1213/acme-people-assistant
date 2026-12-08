import '@testing-library/jest-dom/vitest';
import { cleanup, render, screen } from '@testing-library/react';
import { afterEach, describe, expect, it } from 'vitest';
import { HistoryCard } from './HistoryCard';

afterEach(cleanup);

describe('HistoryCard', () => {
  it('renders an empty state when there are no leave requests', () => {
    render(<HistoryCard data={{ items: [], limit: 10 }} />);

    expect(screen.getByText('Recent Leave History')).toBeInTheDocument();
    expect(
      screen.getByText('You have no leave requests on record.'),
    ).toBeInTheDocument();
  });

  it('renders rows with date ranges and status pills', () => {
    render(
      <HistoryCard
        data={{
          limit: 10,
          items: [
            {
              leave_type: 'Annual',
              start_date: '2026-10-12',
              end_date: '2026-10-14',
              days: 3,
              status: 'approved',
            },
            {
              leave_type: 'Sick',
              start_date: '2026-11-02',
              end_date: '2026-11-02',
              days: 1,
              status: 'pending',
            },
            {
              leave_type: 'Casual',
              start_date: '2026-07-15',
              end_date: '2026-07-16',
              days: 2,
              status: 'rejected',
            },
          ],
        }}
      />,
    );

    expect(screen.getByText('12 Oct – 14 Oct 2026 · 3 days')).toBeInTheDocument();
    expect(screen.getByText('02 Nov 2026 · 1 day')).toBeInTheDocument();
    expect(screen.getByText('15 Jul – 16 Jul 2026 · 2 days')).toBeInTheDocument();
    expect(screen.getByText('Approved')).toBeInTheDocument();
    expect(screen.getByText('Pending')).toBeInTheDocument();
    expect(screen.getByText('Rejected')).toBeInTheDocument();
  });
});
