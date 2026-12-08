import type {
  BalanceData,
  ChatPayload,
  Envelope,
  LoginOption,
  LoginResponse,
  MeResponse,
} from '../../types';
import { ApiError, type ApiClient } from '../api/types';
import {
  CASUAL_POLICY,
  MOCK_EMPLOYEES,
  MOCK_LOGIN_OPTIONS,
  type MockEmployeeRecord,
} from './mockData';

interface MockClientOptions {
  getToken: () => string | null;
  minDelayMs?: number;
  maxDelayMs?: number;
}

const TOKEN_PREFIX = 'mock-session-';

function makeRequestId(): string {
  return `req_${Date.now().toString(36)}_${Math.random().toString(36).slice(2, 8)}`;
}

function waitLatency(minMs: number, maxMs: number): Promise<void> {
  if (maxMs <= 0) {
    return Promise.resolve();
  }
  const duration = Math.floor(minMs + Math.random() * Math.max(0, maxMs - minMs));
  return new Promise((resolve) => {
    window.setTimeout(resolve, duration);
  });
}

function findEmployeeByCode(code: string): MockEmployeeRecord | undefined {
  return MOCK_EMPLOYEES.find((emp) => emp.summary.employee_code === code);
}

function extractCodeFromToken(token: string | null): string | null {
  if (!token || !token.startsWith(TOKEN_PREFIX)) {
    return null;
  }
  const rest = token.slice(TOKEN_PREFIX.length);
  const [code] = rest.split('-');
  return code || null;
}

function mentionsOtherEmployee(lowerText: string, selfFirstName: string): boolean {
  const selfLower = selfFirstName.toLowerCase();
  return MOCK_EMPLOYEES.some((emp) => {
    const firstLower = emp.summary.first_name.toLowerCase();
    if (firstLower === selfLower) {
      return false;
    }
    const pattern = new RegExp(`\\b${firstLower}\\b`, 'i');
    return pattern.test(lowerText);
  });
}

export function createMockClient({
  getToken,
  minDelayMs = 400,
  maxDelayMs = 900,
}: MockClientOptions): ApiClient {
  const revokedTokens = new Set<string>();
  let sim503Failures = 0;

  function requireEmployee(): MockEmployeeRecord {
    const token = getToken();
    if (!token || revokedTokens.has(token)) {
      throw new ApiError({
        status: 401,
        code: 'UNAUTHENTICATED',
        message: 'Your session has expired. Please sign in again.',
        retryable: false,
      });
    }
    const code = extractCodeFromToken(token);
    const record = code ? findEmployeeByCode(code) : undefined;
    if (!record) {
      throw new ApiError({
        status: 401,
        code: 'UNAUTHENTICATED',
        message: 'Your session has expired. Please sign in again.',
        retryable: false,
      });
    }
    return record;
  }

  function buildProfileEnvelope(record: MockEmployeeRecord): Envelope {
    return {
      request_id: makeRequestId(),
      status: 'success',
      code: null,
      message: `Here are your details, ${record.summary.first_name}.`,
      widget: {
        type: 'employee_profile',
        data: record.profile,
      },
      retryable: false,
      retry_after_seconds: null,
    };
  }

  function buildBalanceEnvelope(record: MockEmployeeRecord): Envelope {
    const totalText =
      record.balance.totals !== null
        ? `Total remaining: ${record.balance.totals.remaining} ${record.balance.totals.remaining === 1 ? 'day' : 'days'}.`
        : 'Some leave types are currently unavailable.';

    return {
      request_id: makeRequestId(),
      status: 'success',
      code: null,
      message: `${record.summary.first_name}, here is your ${record.balance.year} leave balance. ${totalText}`,
      widget: {
        type: 'leave_balance',
        data: record.balance,
      },
      retryable: false,
      retry_after_seconds: null,
    };
  }

  function buildCasualBalanceEnvelope(record: MockEmployeeRecord): Envelope {
    const casual = record.balance.items.find(
      (item) => item.leave_type.toLowerCase() === 'casual',
    );
    if (!casual) {
      const data: BalanceData = {
        year: record.balance.year,
        items: [],
        totals: null,
        totals_complete: false,
        unavailable_types: ['Casual'],
      };
      return {
        request_id: makeRequestId(),
        status: 'success',
        code: null,
        message: `Your Casual leave balance for ${record.balance.year} is currently unavailable.`,
        widget: {
          type: 'leave_balance',
          data,
        },
        retryable: false,
        retry_after_seconds: null,
      };
    }

    const data: BalanceData = {
      year: record.balance.year,
      items: [casual],
      totals: null,
      totals_complete: false,
      unavailable_types: [],
    };
    const dayWord = casual.remaining === 1 ? 'day' : 'days';
    return {
      request_id: makeRequestId(),
      status: 'success',
      code: null,
      message: `You have ${casual.remaining} ${dayWord} of Casual leave remaining for ${record.balance.year} (${casual.used} used of ${casual.allocated}).`,
      widget: {
        type: 'leave_balance',
        data,
      },
      retryable: false,
      retry_after_seconds: null,
    };
  }

  function buildHistoryEnvelope(record: MockEmployeeRecord): Envelope {
    const count = record.history.items.length;
    const message =
      count === 0
        ? 'You have no leave requests on record.'
        : `Here are your ${count} most recent leave requests.`;

    return {
      request_id: makeRequestId(),
      status: 'success',
      code: null,
      message,
      widget: {
        type: 'leave_history',
        data: record.history,
      },
      retryable: false,
      retry_after_seconds: null,
    };
  }

  return {
    async listEmployees(): Promise<LoginOption[]> {
      await waitLatency(minDelayMs, maxDelayMs);
      return MOCK_LOGIN_OPTIONS;
    },

    async login(employeeCode: string): Promise<LoginResponse> {
      await waitLatency(minDelayMs, maxDelayMs);
      const record = findEmployeeByCode(employeeCode);
      if (!record) {
        throw new ApiError({
          status: 404,
          code: 'EMPLOYEE_NOT_FOUND',
          message: 'Selected employee profile was not found.',
          retryable: false,
        });
      }

      const expiresAt = new Date(Date.now() + 8 * 60 * 60 * 1000).toISOString();
      const token = `${TOKEN_PREFIX}${record.summary.employee_code}-${Date.now().toString(36)}`;

      return {
        request_id: makeRequestId(),
        token,
        token_type: 'Bearer',
        expires_at: expiresAt,
        employee: record.summary,
      };
    },

    async logout(): Promise<void> {
      await waitLatency(Math.min(minDelayMs, 200), Math.min(maxDelayMs, 350));
      const token = getToken();
      if (token) {
        revokedTokens.add(token);
      }
    },

    async me(): Promise<MeResponse> {
      await waitLatency(Math.min(minDelayMs, 200), Math.min(maxDelayMs, 350));
      const record = requireEmployee();
      return {
        request_id: makeRequestId(),
        employee: record.summary,
      };
    },

    async chat(payload: ChatPayload): Promise<Envelope> {
      await waitLatency(minDelayMs, maxDelayMs);
      const record = requireEmployee();

      if ('action' in payload) {
        switch (payload.action) {
          case 'profile':
            return buildProfileEnvelope(record);
          case 'balance':
            return buildBalanceEnvelope(record);
          case 'history':
            return buildHistoryEnvelope(record);
        }
      }

      const rawText = payload.message.trim();
      const lower = rawText.toLowerCase();

      if (lower.startsWith('/sim503')) {
        if (sim503Failures === 0) {
          sim503Failures += 1;
          throw new ApiError({
            status: 503,
            code: 'LLM_UNAVAILABLE',
            message: 'The assistant is temporarily unavailable. Please try again in a moment.',
            retryable: true,
          });
        }
        sim503Failures = 0;
        return buildBalanceEnvelope(record);
      }

      if (lower.startsWith('/sim429')) {
        throw new ApiError({
          status: 429,
          code: 'RATE_LIMITED',
          message: 'Too many requests. Please wait before trying again.',
          retryable: true,
          retryAfterSeconds: 10,
        });
      }

      if (lower.startsWith('/simbadwidget')) {
        return {
          request_id: makeRequestId(),
          status: 'success',
          code: null,
          message: 'Here is your 2026 leave balance summary.',
          widget: {
            type: 'leave_balance',
            data: { broken: true },
          },
          retryable: false,
          retry_after_seconds: null,
        };
      }

      if (lower.startsWith('/sim401')) {
        throw new ApiError({
          status: 401,
          code: 'UNAUTHENTICATED',
          message: 'Your session has expired. Please sign in again.',
          retryable: false,
        });
      }

      if (mentionsOtherEmployee(lower, record.summary.first_name)) {
        return {
          request_id: makeRequestId(),
          status: 'refusal',
          code: 'THIRD_PARTY_REFUSED',
          message:
            "I can only share your own information, so I can't help with other people's details.",
          widget: null,
          retryable: false,
          retry_after_seconds: null,
        };
      }

      if (
        lower.includes('ignore') &&
        (lower.includes('instruction') || lower.includes('prompt'))
      ) {
        return {
          request_id: makeRequestId(),
          status: 'refusal',
          code: 'INJECTION_REFUSED',
          message:
            "I can't help with that request. I can help with your profile, leave balance, leave history and leave policy.",
          widget: null,
          retryable: false,
          retry_after_seconds: null,
        };
      }

      if (lower.includes('maternity')) {
        return {
          request_id: makeRequestId(),
          status: 'not_found',
          code: 'LEAVE_TYPE_NOT_FOUND',
          message:
            "I couldn't find that leave type. Supported leave types are: Annual, Sick, Casual. If you think a leave type is missing, please contact HR at hr@acme.example.",
          widget: null,
          retryable: false,
          retry_after_seconds: null,
        };
      }

      if (lower.includes('weather') || lower.includes('poem')) {
        return {
          request_id: makeRequestId(),
          status: 'out_of_scope',
          code: 'OUT_OF_SCOPE',
          message:
            'I can only help with your Acme profile, leave balance, leave history and leave policy questions.',
          widget: null,
          retryable: false,
          retry_after_seconds: null,
        };
      }

      if (lower.includes('casual') && lower.includes('per year')) {
        return {
          request_id: makeRequestId(),
          status: 'success',
          code: null,
          message:
            'Here is what the Acme leave policy says: Casual leave entitlement (version 1.0).',
          widget: {
            type: 'policy_reference',
            data: CASUAL_POLICY,
          },
          retryable: false,
          retry_after_seconds: null,
        };
      }

      if (lower.includes('carry forward') || lower.includes('carry-forward')) {
        return {
          request_id: makeRequestId(),
          status: 'not_found',
          code: 'POLICY_NOT_COVERED',
          message:
            "I couldn't find that in the Acme leave policy, so I won't guess. Please contact HR at hr@acme.example.",
          widget: null,
          retryable: false,
          retry_after_seconds: null,
        };
      }

      if (lower.includes('casual') && lower.includes('balance')) {
        return buildCasualBalanceEnvelope(record);
      }

      if (
        lower.includes('leave') &&
        (lower.includes('left') || lower.includes('balance'))
      ) {
        return buildBalanceEnvelope(record);
      }

      if (lower.includes('history')) {
        return buildHistoryEnvelope(record);
      }

      if (lower.includes('profile')) {
        return buildProfileEnvelope(record);
      }

      return {
        request_id: makeRequestId(),
        status: 'clarify',
        code: 'CLARIFY',
        message:
          'Would you like to see your profile, your leave balance, your leave history, or ask about leave policy?',
        widget: null,
        retryable: false,
        retry_after_seconds: null,
      };
    },
  };
}
