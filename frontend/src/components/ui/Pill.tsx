import type { HistoryStatus } from '../../types';

interface PillProps {
  status: HistoryStatus;
}

const STATUS_STYLES: Record<HistoryStatus, string> = {
  approved: 'bg-approved-bg text-approved-ink',
  pending: 'bg-pending-bg text-pending-ink',
  rejected: 'bg-rejected-bg text-rejected-ink',
};

const STATUS_LABELS: Record<HistoryStatus, string> = {
  approved: 'Approved',
  pending: 'Pending',
  rejected: 'Rejected',
};

export function Pill({ status }: PillProps) {
  return (
    <span
      className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium whitespace-nowrap shrink-0 ${STATUS_STYLES[status]}`}
    >
      {STATUS_LABELS[status]}
    </span>
  );
}
