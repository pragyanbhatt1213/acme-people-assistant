import { formatDateRange, formatDays } from '../../lib/format';
import type { HistoryData } from '../../types';
import { Card } from '../ui/Card';
import { Pill } from '../ui/Pill';

interface HistoryCardProps {
  data: HistoryData;
}

export function HistoryCard({ data }: HistoryCardProps) {
  return (
    <Card>
      <div className="px-4 py-3.5 border-b border-border">
        <h3 className="text-sm font-semibold text-ink">Recent Leave History</h3>
      </div>

      {data.items.length === 0 ? (
        <div className="px-4 py-5">
          <p className="text-sm text-muted">You have no leave requests on record.</p>
        </div>
      ) : (
        <ul className="divide-y divide-border">
          {data.items.map((item, idx) => (
            <li
              key={`${item.leave_type}-${item.start_date}-${item.end_date}-${idx}`}
              className="px-4 py-3 flex items-center justify-between gap-4"
            >
              <div className="min-w-0">
                <p className="text-sm font-medium text-ink truncate">
                  {item.leave_type}
                </p>
                <p className="text-xs text-muted tabular-nums mt-0.5">
                  {formatDateRange(item.start_date, item.end_date)} ·{' '}
                  {formatDays(item.days)}
                </p>
              </div>
              <Pill status={item.status} />
            </li>
          ))}
        </ul>
      )}
    </Card>
  );
}
