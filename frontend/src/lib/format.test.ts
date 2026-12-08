import { describe, expect, it } from 'vitest';
import { formatDate, formatDateRange, formatDays, pluralize } from './format';

describe('format helpers', () => {
  it('formats calendar ISO dates in UTC without off-by-one shifts', () => {
    expect(formatDate('2022-03-14')).toBe('14 Mar 2022');
    expect(formatDate('2026-01-01')).toBe('01 Jan 2026');
    expect(formatDate('2026-11-02')).toBe('02 Nov 2026');
    expect(formatDate('2026-12-31')).toBe('31 Dec 2026');
  });

  it('returns raw input for invalid calendar dates', () => {
    expect(formatDate('2026-02-30')).toBe('2026-02-30');
    expect(formatDate('not-a-date')).toBe('not-a-date');
  });

  it('formats single-day and multi-day date ranges', () => {
    expect(formatDateRange('2026-11-02', '2026-11-02')).toBe('02 Nov 2026');
    expect(formatDateRange('2026-10-12', '2026-10-14')).toBe(
      '12 Oct – 14 Oct 2026',
    );
    expect(formatDateRange('2026-12-28', '2027-01-02')).toBe(
      '28 Dec 2026 – 02 Jan 2027',
    );
  });

  it('handles singular and plural forms accurately', () => {
    expect(pluralize(0, 'day')).toBe('days');
    expect(pluralize(1, 'day')).toBe('day');
    expect(pluralize(2, 'day')).toBe('days');
    expect(pluralize(1, 'policy', 'policies')).toBe('policy');
    expect(pluralize(3, 'policy', 'policies')).toBe('policies');
    expect(formatDays(0)).toBe('0 days');
    expect(formatDays(1)).toBe('1 day');
    expect(formatDays(5)).toBe('5 days');
  });
});
