import { Card } from '../ui/Card';

export function WidgetFallback() {
  return (
    <Card className="p-4">
      <p className="text-sm text-muted">This card couldn&apos;t be displayed.</p>
    </Card>
  );
}
