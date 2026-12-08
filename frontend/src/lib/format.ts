const MONTHS_SHORT = [
  'Jan',
  'Feb',
  'Mar',
  'Apr',
  'May',
  'Jun',
  'Jul',
  'Aug',
  'Sep',
  'Oct',
  'Nov',
  'Dec',
] as const;

interface CalendarDateParts {
  year: number;
  month: number;
  day: number;
}

function parseCalendarDate(isoDate: string): CalendarDateParts | null {
  const match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(isoDate);
  if (!match) {
    return null;
  }
  const year = Number(match[1]);
  const month = Number(match[2]);
  const day = Number(match[3]);
  const utc = new Date(Date.UTC(year, month - 1, day));
  if (
    utc.getUTCFullYear() !== year ||
    utc.getUTCMonth() !== month - 1 ||
    utc.getUTCDate() !== day
  ) {
    return null;
  }
  return { year, month, day };
}

function padDay(day: number): string {
  return String(day).padStart(2, '0');
}

export function formatDate(isoDate: string): string {
  const parts = parseCalendarDate(isoDate);
  if (!parts) {
    return isoDate;
  }
  return `${padDay(parts.day)} ${MONTHS_SHORT[parts.month - 1]} ${parts.year}`;
}

export function formatDateRange(startDate: string, endDate: string): string {
  if (startDate === endDate) {
    return formatDate(startDate);
  }
  const start = parseCalendarDate(startDate);
  const end = parseCalendarDate(endDate);
  if (!start || !end) {
    return `${startDate} – ${endDate}`;
  }
  if (start.year === end.year) {
    return `${padDay(start.day)} ${MONTHS_SHORT[start.month - 1]} – ${padDay(end.day)} ${MONTHS_SHORT[end.month - 1]} ${end.year}`;
  }
  return `${formatDate(startDate)} – ${formatDate(endDate)}`;
}

export function pluralize(count: number, singular: string, plural?: string): string {
  return count === 1 ? singular : (plural ?? `${singular}s`);
}

export function formatDays(count: number): string {
  return `${count} ${pluralize(count, 'day')}`;
}
