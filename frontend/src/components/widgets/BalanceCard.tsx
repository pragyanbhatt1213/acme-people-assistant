import { formatDays } from '../../lib/format';
import type { BalanceData } from '../../types';
import { Card } from '../ui/Card';

interface BalanceCardProps {
  data: BalanceData;
}

export function BalanceCard({ data }: BalanceCardProps) {
  const hasFooter = data.totals !== null || data.unavailable_types.length > 0;

  return (
    <Card>
      <div className="px-4 py-3.5 border-b border-border">
        <h3 className="text-sm font-semibold text-ink tabular-nums">
          Leave Balance · {data.year}
        </h3>
      </div>

      {data.items.length === 0 ? (
        <div className="px-4 py-5">
          <p className="text-sm text-muted">No balance records found.</p>
        </div>
      ) : (
        <ul className="divide-y divide-border">
          {data.items.map((item) => {
            const pct =
              item.allocated > 0
                ? Math.min(100, Math.max(0, (item.used / item.allocated) * 100))
                : 0;

            return (
              <li key={item.leave_type} className="px-4 py-3.5 space-y-2">
                <div className="flex items-baseline justify-between gap-3">
                  <span className="text-sm font-medium text-ink">
                    {item.leave_type}
                  </span>
                  <span className="text-base font-semibold text-ink tabular-nums">
                    {formatDays(item.remaining)} left
                  </span>
                </div>

                <div
                  className="h-1.5 w-full rounded-full bg-subtle overflow-hidden"
                  aria-hidden="true"
                >
                  <svg
                    className="block h-full w-full"
                    viewBox="0 0 100 6"
                    preserveAspectRatio="none"
                    aria-hidden="true"
                  >
                    <rect
                      className="fill-[var(--color-accent)]"
                      width={pct}
                      height="6"
                      rx="3"
                    />
                  </svg>
                </div>

                <div className="flex items-center justify-between gap-3 text-xs text-muted tabular-nums">
                  <span>
                    {item.used} used of {item.allocated}
                  </span>
                  {item.pending > 0 && <span>{item.pending} pending</span>}
                </div>
              </li>
            );
          })}
        </ul>
      )}

      {hasFooter && (
        <div className="px-4 py-2.5 bg-subtle/60 border-t border-border space-y-1 text-xs text-muted">
          {data.totals !== null && (
            <p className="font-medium text-ink tabular-nums">
              Total remaining: {formatDays(data.totals.remaining)}
            </p>
          )}
          {data.unavailable_types.length > 0 && (
            <p>Balance unavailable: {data.unavailable_types.join(', ')}</p>
          )}
        </div>
      )}
    </Card>
  );
}
