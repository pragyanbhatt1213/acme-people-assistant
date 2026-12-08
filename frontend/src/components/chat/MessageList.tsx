import { useEffect, useRef } from 'react';
import type { ChatMessage, ChatPayload } from '../../types';
import { AssistantMessage } from './AssistantMessage';
import { ErrorCard } from './ErrorCard';
import { TypingIndicator } from './TypingIndicator';
import { UserBubble } from './UserBubble';

interface MessageListProps {
  firstName: string;
  messages: ChatMessage[];
  isSending: boolean;
  isRateLimited: boolean;
  onRetry: (errorMessageId: string, payload: ChatPayload) => void;
}

export function MessageList({
  firstName,
  messages,
  isSending,
  isRateLimited,
  onRetry,
}: MessageListProps) {
  const bottomRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    const el = bottomRef.current;
    if (el && typeof el.scrollIntoView === 'function') {
      el.scrollIntoView({ behavior: 'smooth', block: 'end' });
    }
  }, [messages.length, isSending]);

  return (
    <div
      aria-live="polite"
      className="flex-1 overflow-y-auto py-6 space-y-5 min-h-0"
    >
      {messages.length === 0 && !isSending ? (
        <div className="pt-8 pb-4">
          <p className="text-base sm:text-[17px] text-ink leading-relaxed">
            Hi {firstName}. Ask about your profile, leave balance, leave history or leave policy.
          </p>
        </div>
      ) : (
        messages.map((msg) => {
          switch (msg.role) {
            case 'user':
              return <UserBubble key={msg.id} text={msg.text} />;
            case 'assistant':
              return (
                <AssistantMessage key={msg.id} envelope={msg.envelope} />
              );
            case 'error':
              return (
                <ErrorCard
                  key={msg.id}
                  error={msg.error}
                  disabled={isSending || isRateLimited}
                  onRetry={
                    msg.error.retryPayload
                      ? () => onRetry(msg.id, msg.error.retryPayload!)
                      : undefined
                  }
                  onTryAlternate={
                    msg.error.alternatePayload
                      ? () => onRetry(msg.id, msg.error.alternatePayload!)
                      : undefined
                  }
                />
              );
          }
        })
      )}

      {isSending && <TypingIndicator />}
      <div ref={bottomRef} />
    </div>
  );
}
