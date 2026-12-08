import { useState, type FormEvent } from 'react';

const MAX_LENGTH = 500;
const COUNTER_THRESHOLD = 450;

interface ChatInputProps {
  onSend: (message: string) => void;
  disabled?: boolean;
}

export function ChatInput({ onSend, disabled = false }: ChatInputProps) {
  const [value, setValue] = useState('');

  const trimmed = value.trim();
  const canSend = trimmed.length > 0 && !disabled;

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!canSend) {
      return;
    }
    onSend(trimmed);
    setValue('');
  }

  return (
    <form onSubmit={handleSubmit} className="space-y-1.5">
      <div className="bg-surface border border-border rounded-2xl pl-3.5 pr-1.5 py-1.5 sm:pl-4 sm:pr-2 sm:py-2 flex items-center gap-2 focus-within:ring-2 focus-within:ring-ink/25">
        <label htmlFor="chat-input" className="sr-only">
          Ask a question
        </label>
        <input
          id="chat-input"
          type="text"
          value={value}
          onChange={(e) => setValue(e.target.value)}
          maxLength={MAX_LENGTH}
          disabled={disabled}
          placeholder="Ask about your profile, leave balance, or policy..."
          className="flex-1 bg-transparent text-sm sm:text-[15px] text-ink placeholder:text-muted focus:outline-none disabled:opacity-55 disabled:cursor-not-allowed min-w-0"
        />
        <button
          type="submit"
          disabled={!canSend}
          aria-label="Send message"
          className="w-9 h-9 rounded-full bg-accent text-accent-ink flex items-center justify-center shrink-0 transition-opacity hover:opacity-90 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ink focus-visible:ring-offset-2 focus-visible:ring-offset-surface disabled:opacity-35 disabled:cursor-not-allowed"
        >
          <svg
            className="w-4 h-4"
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth="2.2"
            strokeLinecap="round"
            strokeLinejoin="round"
            aria-hidden="true"
          >
            <path d="M5 12h14M13 6l6 6-6 6" />
          </svg>
        </button>
      </div>

      {value.length >= COUNTER_THRESHOLD && (
        <p className="text-right text-xs text-muted tabular-nums pr-1">
          {value.length}/{MAX_LENGTH}
        </p>
      )}
    </form>
  );
}
