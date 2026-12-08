import { Card } from '../ui/Card';

interface NoticeCardProps {
  message: string;
  code?: string | null;
}

export function NoticeCard({ message, code }: NoticeCardProps) {
  const showPolicyFooter = code === 'POLICY_NOT_COVERED';

  return (
    <Card>
      <div className="px-4 py-3.5 flex items-start gap-2.5">
        <svg
          className="w-4 h-4 text-muted shrink-0 mt-0.5"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="2"
          strokeLinecap="round"
          strokeLinejoin="round"
          aria-hidden="true"
        >
          <circle cx="12" cy="12" r="10" />
          <path d="M12 16v-4M12 8h.01" />
        </svg>
        <p className="text-sm text-ink leading-relaxed whitespace-pre-wrap">
          {message}
        </p>
      </div>
      {showPolicyFooter && (
        <div className="px-4 py-2.5 bg-subtle/60 border-t border-border text-xs text-muted">
          Not covered in the approved leave policy
        </div>
      )}
    </Card>
  );
}
