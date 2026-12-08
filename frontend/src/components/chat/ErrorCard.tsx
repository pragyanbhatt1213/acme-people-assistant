import type { ChatErrorInfo } from '../../types';
import { Button } from '../ui/Button';
import { Card } from '../ui/Card';

interface ErrorCardProps {
  error: ChatErrorInfo;
  onRetry?: () => void;
  onTryAlternate?: () => void;
  disabled?: boolean;
}

export function ErrorCard({
  error,
  onRetry,
  onTryAlternate,
  disabled = false,
}: ErrorCardProps) {
  return (
    <Card className="border-rejected-ink/30">
      <div className="px-4 py-3.5 flex items-start justify-between gap-3">
        <div className="flex items-start gap-2.5 min-w-0">
          <svg
            className="w-4 h-4 text-rejected-ink shrink-0 mt-0.5"
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth="2"
            strokeLinecap="round"
            strokeLinejoin="round"
            aria-hidden="true"
          >
            <circle cx="12" cy="12" r="10" />
            <path d="M12 8v4M12 16h.01" />
          </svg>
          <p className="text-sm text-ink leading-relaxed whitespace-pre-wrap">
            {error.message}
          </p>
        </div>

        <div className="flex flex-wrap justify-end gap-2">
          {error.retryable && onRetry && (
            <Button
              variant="outline"
              size="sm"
              onClick={onRetry}
              disabled={disabled}
            >
              Retry
            </Button>
          )}
          {onTryAlternate && (
            <Button
              variant="primary"
              size="sm"
              onClick={onTryAlternate}
              disabled={disabled}
            >
              Try other model
            </Button>
          )}
        </div>
      </div>
    </Card>
  );
}
