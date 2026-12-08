import { useCallback, useEffect, useState } from 'react';
import { ApiError, apiClient, type ApiClient } from '../services/api';
import { clearSession, getSession, setSession } from '../services/session';
import type { EmployeeSummary } from '../types';

export type SessionStatus = 'checking' | 'unauthenticated' | 'authenticated';

interface SessionState {
  status: SessionStatus;
  employee: EmployeeSummary | null;
  sessionMessage: string | null;
}

export function useSession(client: ApiClient = apiClient) {
  const [state, setState] = useState<SessionState>(() => {
    const existing = getSession();
    return existing
      ? { status: 'checking', employee: null, sessionMessage: null }
      : { status: 'unauthenticated', employee: null, sessionMessage: null };
  });

  useEffect(() => {
    const existing = getSession();
    if (!existing) {
      return;
    }

    let cancelled = false;

    client
      .me()
      .then((res) => {
        if (cancelled) {
          return;
        }
        setSession({
          token: existing.token,
          expires_at: existing.expires_at,
          employee: res.employee,
        });
        setState({
          status: 'authenticated',
          employee: res.employee,
          sessionMessage: null,
        });
      })
      .catch((err: unknown) => {
        if (cancelled) {
          return;
        }
        clearSession();
        const message =
          err instanceof ApiError && err.status === 401
            ? err.message
            : 'Your session has expired. Please sign in again.';
        setState({
          status: 'unauthenticated',
          employee: null,
          sessionMessage: message,
        });
      });

    return () => {
      cancelled = true;
    };
  }, [client]);

  const signIn = useCallback(
    async (employeeCode: string) => {
      const response = await client.login(employeeCode);
      setSession({
        token: response.token,
        expires_at: response.expires_at,
        employee: response.employee,
      });
      setState({
        status: 'authenticated',
        employee: response.employee,
        sessionMessage: null,
      });
    },
    [client],
  );

  const signOut = useCallback(async () => {
    try {
      if (getSession()) {
        await client.logout();
      }
    } catch {
      // Return to login even if logout request fails.
    } finally {
      clearSession();
      setState({
        status: 'unauthenticated',
        employee: null,
        sessionMessage: null,
      });
    }
  }, [client]);

  const expireSession = useCallback((message?: string) => {
    clearSession();
    setState({
      status: 'unauthenticated',
      employee: null,
      sessionMessage: message || 'Your session has expired. Please sign in again.',
    });
  }, []);

  return {
    status: state.status,
    employee: state.employee,
    sessionMessage: state.sessionMessage,
    signIn,
    signOut,
    expireSession,
  };
}
