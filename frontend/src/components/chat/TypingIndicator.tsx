export function TypingIndicator() {
  return (
    <div
      role="status"
      aria-label="Assistant is typing"
      className="inline-flex items-center gap-1.5 px-3.5 py-2.5 rounded-2xl bg-surface border border-border"
    >
      <span className="typing-dot w-1.5 h-1.5 rounded-full bg-muted" />
      <span className="typing-dot w-1.5 h-1.5 rounded-full bg-muted" />
      <span className="typing-dot w-1.5 h-1.5 rounded-full bg-muted" />
      <span className="sr-only">Assistant is typing</span>
    </div>
  );
}
