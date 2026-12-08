import { afterEach, describe, expect, it, vi } from 'vitest';
import { createHttpClient } from './httpClient';
import { ApiError } from './types';

afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

describe('HTTP API client', () => {
  it('rejects a malformed logout envelope instead of treating it as success', async () => {
    const fetchMock = vi.fn().mockResolvedValue({
      ok: true,
      status: 200,
      headers: new Headers(),
      json: async () => ({ status: 'success' }),
    } as Response);
    vi.stubGlobal('fetch', fetchMock);
    const client = createHttpClient({
      apiBase: '/api/v1',
      getToken: () => 'opaque-session-token',
    });

    await expect(client.logout()).rejects.toMatchObject({
      code: 'BAD_RESPONSE',
      retryable: true,
    });
    expect(fetchMock).toHaveBeenCalledWith(
      '/api/v1/auth/logout',
      expect.objectContaining({ credentials: 'omit' }),
    );
  });

  it('uses the Retry-After response header when the 429 envelope omits a delay', async () => {
    const fetchMock = vi.fn().mockResolvedValue({
      ok: false,
      status: 429,
      headers: new Headers({ 'Retry-After': '9' }),
      json: async () => ({
        request_id: 'req_limited',
        status: 'error',
        code: 'RATE_LIMITED',
        message: 'Please wait.',
        widget: null,
        retryable: true,
        retry_after_seconds: null,
      }),
    } as Response);
    vi.stubGlobal('fetch', fetchMock);
    const client = createHttpClient({
      apiBase: '/api/v1',
      getToken: () => 'opaque-session-token',
    });

    await expect(client.chat({ action: 'balance' })).rejects.toMatchObject({
      status: 429,
      code: 'RATE_LIMITED',
      retryAfterSeconds: 9,
    } satisfies Partial<ApiError>);
  });

  it('sends only the fixed alternate preference for a user-selected model retry', async () => {
    const fetchMock = vi.fn().mockResolvedValue({
      ok: true,
      status: 200,
      headers: new Headers(),
      json: async () => ({
        request_id: 'req_alt',
        status: 'clarify',
        code: 'CLARIFY',
        message: 'How can I help?',
        widget: null,
        retryable: false,
        retry_after_seconds: null,
      }),
    } as Response);
    vi.stubGlobal('fetch', fetchMock);
    const client = createHttpClient({
      apiBase: '/api/v1',
      getToken: () => 'opaque-session-token',
    });

    await client.chat({ message: 'Check my balance', modelPreference: 'alternate' });

    const [, request] = fetchMock.mock.calls[0];
    expect(JSON.parse(request.body)).toEqual({
      message: 'Check my balance',
      model_preference: 'alternate',
    });
  });

  it('surfaces the chat request timeout as a retryable timeout error', async () => {
    vi.useFakeTimers();
    const fetchMock = vi.fn(
      (_input: RequestInfo | URL, init?: RequestInit) =>
        new Promise<Response>((_resolve, reject) => {
          init?.signal?.addEventListener('abort', () => {
            reject(new DOMException('Request aborted', 'AbortError'));
          });
        }),
    );
    vi.stubGlobal('fetch', fetchMock);
    const client = createHttpClient({
      apiBase: '/api/v1',
      getToken: () => 'opaque-session-token',
    });

    const result = expect(client.chat({ message: 'Check my balance' })).rejects.toMatchObject({
      code: 'REQUEST_TIMEOUT',
      retryable: true,
    });
    await vi.advanceTimersByTimeAsync(15_000);
    await result;
  });
});
