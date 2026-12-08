import { pluralize } from '../../lib/format';
import type { ChatMessage, ChatPayload } from '../../types';
import { ChatInput } from './ChatInput';
import { MessageList } from './MessageList';
import { QuickChips } from './QuickChips';

interface ChatWindowProps {
  firstName: string;
  messages: ChatMessage[];
  isSending: boolean;
  rateLimitSeconds: number;
  isRateLimited: boolean;
  onSendText: (text: string) => void;
  onSelectQuickAction: (label: string, payload: ChatPayload) => void;
  onRetry: (errorMessageId: string, payload: ChatPayload) => void;
}

export function ChatWindow({
  firstName,
  messages,
  isSending,
  rateLimitSeconds,
  isRateLimited,
  onSendText,
  onSelectQuickAction,
  onRetry,
}: ChatWindowProps) {
  const inputDisabled = isSending || isRateLimited;

  return (
    <main className="flex-1 flex flex-col min-h-0 w-full max-w-[576px] mx-auto px-4">
      <MessageList
        firstName={firstName}
        messages={messages}
        isSending={isSending}
        isRateLimited={isRateLimited}
        onRetry={onRetry}
      />

      <div className="pb-5 pt-2 space-y-2.5 shrink-0">
        {isRateLimited && (
          <div
            role="status"
            aria-live="polite"
            className="px-3.5 py-2 rounded-xl bg-pending-bg text-pending-ink text-xs sm:text-sm font-medium tabular-nums"
          >
            You&apos;re sending messages too quickly. Please wait{' '}
            {rateLimitSeconds} {pluralize(rateLimitSeconds, 'second')}.
          </div>
        )}

        <QuickChips onSelect={onSelectQuickAction} disabled={inputDisabled} />

        <ChatInput onSend={onSendText} disabled={inputDisabled} />
      </div>
    </main>
  );
}
