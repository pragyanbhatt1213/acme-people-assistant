import { formatDate } from '../../lib/format';
import type { ProfileData } from '../../types';
import { Card } from '../ui/Card';

interface ProfileCardProps {
  data: ProfileData;
}

export function ProfileCard({ data }: ProfileCardProps) {
  const rows = [
    { label: 'Name', value: data.name },
    { label: 'Employee ID', value: `EMP-${data.employee_code}` },
    { label: 'Department', value: data.department },
    { label: 'Designation', value: data.designation },
    { label: 'Manager', value: data.manager_name ?? '—' },
    { label: 'Joined', value: formatDate(data.join_date) },
    { label: 'Location', value: data.location },
  ];

  return (
    <Card>
      <div className="px-4 py-3.5 border-b border-border">
        <h3 className="text-sm font-semibold text-ink">Your Profile</h3>
      </div>
      <dl className="divide-y divide-border">
        {rows.map((row) => (
          <div
            key={row.label}
            className="px-4 py-2.5 flex items-baseline justify-between gap-4 text-sm"
          >
            <dt className="text-muted shrink-0">{row.label}</dt>
            <dd className="text-ink font-medium text-right tabular-nums break-words">
              {row.value}
            </dd>
          </div>
        ))}
      </dl>
    </Card>
  );
}
