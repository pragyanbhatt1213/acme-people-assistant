import { useCallback, useRef, useState } from 'react';
import { ApiError, apiClient, type ApiClient } from '../services/api';
import type { ChatMessage, ChatPayload } from '../types';
import { useCountdown } from './useCountdown';

interface UseChatOptions {
  client?: ApiClient;
  onUnauthorized: (message?: string) => void;
}

function makeMessageId(prefix: string): string {
  return `${prefix}_${Date.now().toString(36)}_${Math.random().toString(36).slice(2, 7)}`;
}

function getAlternatePayload(
  payload: ChatPayload,
  errorCode: string | null | undefined,
): ChatPayload | undefined {
  if (
    !('message' in payload) ||
    (errorCode !== 'REQUEST_TIMEOUT' && errorCode !== 'LLM_UNAVAILABLE')
  ) {
    return undefined;
  }

  return {
    message: payload.message,
    modelPreference: payload.modelPreference === 'alternate' ? 'primary' : 'alternate',
  };
}

export function useChat({ client = apiClient, onUnauthorized }: UseChatOptions) {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [isSending, setIsSending] = useState(false);
  const inFlightRef = useRef(false);
  const {
    secondsLeft: rateLimitSeconds,
    isActive: isRateLimited,
    startCountdown,
    resetCountdown,
  } = useCountdown();

  const executePayload = useCallback(
    async (payload: ChatPayload, replaceErrorId?: string) => {
      if (inFlightRef.current) {
        return;
      }

      inFlightRef.current = true;
      setIsSending(true);

      try {
        const envelope = await client.chat(payload);

        if (
          envelope.retry_after_seconds &&
          envelope.retry_after_seconds > 0
        ) {
          startCountdown(envelope.retry_after_seconds);
        }

        const nextMessage: ChatMessage =
          envelope.status === 'error'
            ? {
                id: makeMessageId('err'),
                role: 'error',
                error: {
                  code: envelope.code ?? 'ERROR',
                  message: envelope.message,
                  retryable: envelope.retryable,
                  retryAfterSeconds: envelope.retry_after_seconds ?? undefined,
                  retryPayload: envelope.retryable ? payload : undefined,
                  alternatePayload: getAlternatePayload(payload, envelope.code),
                },
              }
            : {
                id: makeMessageId('ast'),
                role: 'assistant',
                envelope,
              };

        setMessages((prev) => {
          const filtered = replaceErrorId
            ? prev.filter((msg) => msg.id !== replaceErrorId)
            : prev;
          return [...filtered, nextMessage];
        });
      } catch (err: unknown) {
        if (err instanceof ApiError && (err.status === 401 || err.code === 'UNAUTHENTICATED')) {
          onUnauthorized(err.message);
          return;
        }

        const apiErr =
          err instanceof ApiError
            ? err
            : new ApiError({
                status: 0,
                code: 'UNKNOWN_ERROR',
                message: 'Something went wrong. Please try again.',
                retryable: true,
              });

        if (apiErr.status === 429) {
          const waitSeconds = apiErr.retryAfterSeconds ?? 10;
          startCountdown(waitSeconds);
        }

        const errorMessage: ChatMessage = {
          id: makeMessageId('err'),
          role: 'error',
          error: {
            code: apiErr.code,
            message: apiErr.message,
            retryable: apiErr.retryable,
            retryAfterSeconds: apiErr.retryAfterSeconds,
            retryPayload: apiErr.retryable ? payload : undefined,
            alternatePayload: getAlternatePayload(payload, apiErr.code),
          },
        };

        setMessages((prev) => {
          const filtered = replaceErrorId
            ? prev.filter((msg) => msg.id !== replaceErrorId)
            : prev;
          return [...filtered, errorMessage];
        });
      } finally {
        inFlightRef.current = false;
        setIsSending(false);
      }
    },
    [client, onUnauthorized, startCountdown],
  );

  const sendMessage = useCallback(
    async (displayText: string, payload: ChatPayload) => {
      if (inFlightRef.current || isRateLimited) {
        return;
      }

      if ('message' in payload) {
        const trimmed = payload.message.trim();
        if (!trimmed) {
          return;
        }
      }

      const trimmedDisplay = displayText.trim();
      if (!trimmedDisplay) {
        return;
      }

      const userMessage: ChatMessage = {
        id: makeMessageId('usr'),
        role: 'user',
        text: trimmedDisplay,
      };

      setMessages((prev) => [...prev, userMessage]);
      const normalizedPayload: ChatPayload =
        'message' in payload
          ? { message: payload.message.trim() }
          : { action: payload.action };

      await executePayload(normalizedPayload);
    },
    [executePayload, isRateLimited],
  );

  const retryMessage = useCallback(
    async (errorMessageId: string, payload: ChatPayload) => {
      if (inFlightRef.current || isRateLimited) {
        return;
      }
      await executePayload(payload, errorMessageId);
    },
    [executePayload, isRateLimited],
  );

  const clearMessages = useCallback(() => {
    setMessages([]);
    resetCountdown();
  }, [resetCountdown]);

  return {
    messages,
    isSending,
    rateLimitSeconds,
    isRateLimited,
    sendMessage,
    retryMessage,
    clearMessages,
  };
}
