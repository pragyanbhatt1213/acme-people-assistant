import type { Envelope } from '../../types';
import { WidgetRenderer } from '../widgets/WidgetRenderer';
import { NoticeCard } from './NoticeCard';

interface AssistantMessageProps {
  envelope: Envelope;
}

export function AssistantMessage({ envelope }: AssistantMessageProps) {
  const hasWidget = envelope.widget !== null && envelope.widget !== undefined;

  if (!hasWidget) {
    return <NoticeCard message={envelope.message} code={envelope.code} />;
  }

  return (
    <div className="space-y-3">
      <p className="text-sm sm:text-[15px] text-ink leading-relaxed whitespace-pre-wrap">
        {envelope.message}
      </p>
      <WidgetRenderer widget={envelope.widget} />
    </div>
  );
}
