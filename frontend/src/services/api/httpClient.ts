import {
  EnvelopeSchema,
  LoginOptionListSchema,
  LoginResponseSchema,
  MeResponseSchema,
} from '../../schemas/api';
import type {
  ChatPayload,
  Envelope,
  LoginOption,
  LoginResponse,
  MeResponse,
} from '../../types';
import { ApiError, type ApiClient } from './types';

const REQUEST_TIMEOUT_MS = 20_000;
const CHAT_REQUEST_TIMEOUT_MS = 15_000;

interface HttpClientOptions {
  apiBase: string;
  getToken: () => string | null;
}

function parseRetryAfterHeader(headerValue: string | null): number | undefined {
  if (!headerValue) {
    return undefined;
  }
  const seconds = Number(headerValue.trim());
  if (Number.isInteger(seconds) && seconds > 0) {
    return seconds;
  }
  return undefined;
}

async function readJsonSafe(response: Response): Promise<unknown> {
  try {
    return await response.json();
  } catch {
    return null;
  }
}

function buildApiErrorFromResponse(
  response: Response,
  rawBody: unknown,
): ApiError {
  const parsedEnvelope = EnvelopeSchema.safeParse(rawBody);
  const retryHeader = parseRetryAfterHeader(response.headers.get('Retry-After'));

  if (response.status === 401) {
    const message = parsedEnvelope.success
      ? parsedEnvelope.data.message
      : 'Your session has expired. Please sign in again.';
    return new ApiError({
      status: 401,
      code: 'UNAUTHENTICATED',
      message,
      retryable: false,
    });
  }

  if (response.status === 429) {
    const retryAfterSeconds = parsedEnvelope.success
      ? (parsedEnvelope.data.retry_after_seconds ?? retryHeader)
      : retryHeader;
    const message = parsedEnvelope.success
      ? parsedEnvelope.data.message
      : 'Too many requests. Please wait before trying again.';
    const code = parsedEnvelope.success
      ? (parsedEnvelope.data.code ?? 'RATE_LIMITED')
      : 'RATE_LIMITED';
    return new ApiError({
      status: 429,
      code,
      message,
      retryable: true,
      retryAfterSeconds,
    });
  }

  if (parsedEnvelope.success) {
    return new ApiError({
      status: response.status,
      code: parsedEnvelope.data.code ?? `HTTP_${response.status}`,
      message: parsedEnvelope.data.message,
      retryable: parsedEnvelope.data.retryable,
      retryAfterSeconds: parsedEnvelope.data.retry_after_seconds ?? retryHeader,
    });
  }

  return new ApiError({
    status: response.status,
    code: 'SERVER_ERROR',
    message: 'Something went wrong. Please try again.',
    retryable: response.status >= 500,
  });
}

export function createHttpClient({ apiBase, getToken }: HttpClientOptions): ApiClient {
  async function requestJson<T>(
    path: string,
    init: {
      method: 'GET' | 'POST';
      auth: boolean;
      body?: unknown;
      timeoutMs?: number;
      parse: (raw: unknown) => T | null;
    },
  ): Promise<T> {
    const headers: Record<string, string> = {
      Accept: 'application/json',
    };

    if (init.auth) {
      const token = getToken();
      if (!token) {
        throw new ApiError({
          status: 401,
          code: 'UNAUTHENTICATED',
          message: 'Your session has expired. Please sign in again.',
          retryable: false,
        });
      }
      headers.Authorization = `Bearer ${token}`;
    }

    let bodyString: string | undefined;
    if (init.body !== undefined) {
      headers['Content-Type'] = 'application/json';
      bodyString = JSON.stringify(init.body);
    }

    const controller = new AbortController();
    const timeoutId = window.setTimeout(() => {
      controller.abort();
    }, init.timeoutMs ?? REQUEST_TIMEOUT_MS);

    let response: Response;
    try {
      response = await fetch(`${apiBase}${path}`, {
        method: init.method,
        headers,
        body: bodyString,
        credentials: 'omit',
        signal: controller.signal,
      });
    } catch {
      const timedOut = controller.signal.aborted;
      throw new ApiError({
        status: 0,
        code: timedOut ? 'REQUEST_TIMEOUT' : 'NETWORK_ERROR',
        message: timedOut
          ? 'The assistant is temporarily unavailable. Please try again in a moment.'
          : "Can't reach the server. Check your connection and try again.",
        retryable: true,
      });
    } finally {
      window.clearTimeout(timeoutId);
    }

    const rawBody = await readJsonSafe(response);

    if (!response.ok) {
      throw buildApiErrorFromResponse(response, rawBody);
    }

    if (rawBody === null) {
      throw new ApiError({
        status: response.status,
        code: 'BAD_RESPONSE',
        message: 'Received an unexpected response from the server.',
        retryable: true,
      });
    }

    const parsed = init.parse(rawBody);
    if (parsed === null) {
      throw new ApiError({
        status: response.status,
        code: 'BAD_RESPONSE',
        message: 'Received an unexpected response from the server.',
        retryable: true,
      });
    }

    return parsed;
  }

  return {
    listEmployees(): Promise<LoginOption[]> {
      return requestJson('/auth/employees', {
        method: 'GET',
        auth: false,
        parse(raw) {
          const result = LoginOptionListSchema.safeParse(raw);
          return result.success ? result.data : null;
        },
      });
    },

    login(employeeCode: string): Promise<LoginResponse> {
      return requestJson('/auth/login', {
        method: 'POST',
        auth: false,
        body: { employee_code: employeeCode },
        parse(raw) {
          const result = LoginResponseSchema.safeParse(raw);
          return result.success ? result.data : null;
        },
      });
    },

    async logout(): Promise<void> {
      await requestJson('/auth/logout', {
        method: 'POST',
        auth: true,
        parse(raw) {
          const result = EnvelopeSchema.safeParse(raw);
          return result.success && result.data.status === 'success'
            ? true
            : null;
        },
      });
    },

    me(): Promise<MeResponse> {
      return requestJson('/auth/me', {
        method: 'GET',
        auth: true,
        parse(raw) {
          const result = MeResponseSchema.safeParse(raw);
          return result.success ? result.data : null;
        },
      });
    },

    chat(payload: ChatPayload): Promise<Envelope> {
      const body =
        'action' in payload
          ? { action: payload.action }
          : {
              message: payload.message,
              ...(payload.modelPreference
                ? { model_preference: payload.modelPreference }
                : {}),
            };

      return requestJson('/chat', {
        method: 'POST',
        auth: true,
        body,
        timeoutMs: CHAT_REQUEST_TIMEOUT_MS,
        parse(raw) {
          const result = EnvelopeSchema.safeParse(raw);
          return result.success ? result.data : null;
        },
      });
    },
  };
}
