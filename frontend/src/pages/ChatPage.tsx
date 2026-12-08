import { useState } from 'react';
import { ChatWindow } from '../components/chat/ChatWindow';
import { AppHeader } from '../components/layout/AppHeader';
import { useChat } from '../hooks/useChat';
import type { Theme } from '../hooks/useTheme';
import { apiClient, type ApiClient } from '../services/api';
import type { EmployeeSummary } from '../types';

interface ChatPageProps {
  employee: EmployeeSummary;
  theme: Theme;
  onToggleTheme: () => void;
  onSignOut: () => Promise<void>;
  onUnauthorized: (message?: string) => void;
  client?: ApiClient;
}

export function ChatPage({
  employee,
  theme,
  onToggleTheme,
  onSignOut,
  onUnauthorized,
  client = apiClient,
}: ChatPageProps) {
  const [isSigningOut, setIsSigningOut] = useState(false);
  const {
    messages,
    isSending,
    rateLimitSeconds,
    isRateLimited,
    sendMessage,
    retryMessage,
    clearMessages,
  } = useChat({ client, onUnauthorized });

  async function handleSignOut() {
    if (isSigningOut) {
      return;
    }
    setIsSigningOut(true);
    try {
      clearMessages();
      await onSignOut();
    } finally {
      setIsSigningOut(false);
    }
  }

  return (
    <div className="h-screen flex flex-col bg-canvas text-ink">
      <AppHeader
        employee={employee}
        theme={theme}
        onToggleTheme={onToggleTheme}
        onSignOut={() => void handleSignOut()}
        isSigningOut={isSigningOut}
      />

      <ChatWindow
        firstName={employee.first_name}
        messages={messages}
        isSending={isSending}
        rateLimitSeconds={rateLimitSeconds}
        isRateLimited={isRateLimited}
        onSendText={(text) => void sendMessage(text, { message: text })}
        onSelectQuickAction={(label, payload) =>
          void sendMessage(label, payload)
        }
        onRetry={(errorId, payload) => void retryMessage(errorId, payload)}
      />
    </div>
  );
}
