import { WidgetSchema } from '../../schemas/api';
import { BalanceCard } from './BalanceCard';
import { HistoryCard } from './HistoryCard';
import { PolicyCard } from './PolicyCard';
import { ProfileCard } from './ProfileCard';
import { WidgetBoundary } from './WidgetBoundary';
import { WidgetFallback } from './WidgetFallback';

interface WidgetRendererProps {
  widget: unknown;
}

export function WidgetRenderer({ widget }: WidgetRendererProps) {
  const parsed = WidgetSchema.safeParse(widget);

  if (!parsed.success) {
    return <WidgetFallback />;
  }

  const validWidget = parsed.data;

  return (
    <WidgetBoundary>
      {(() => {
        switch (validWidget.type) {
          case 'employee_profile':
            return <ProfileCard data={validWidget.data} />;
          case 'leave_balance':
            return <BalanceCard data={validWidget.data} />;
          case 'leave_history':
            return <HistoryCard data={validWidget.data} />;
          case 'policy_reference':
            return <PolicyCard data={validWidget.data} />;
        }
      })()}
    </WidgetBoundary>
  );
}
