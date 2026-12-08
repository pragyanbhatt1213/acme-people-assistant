import { useCallback, useEffect, useState, type FormEvent } from 'react';
import { Button } from '../components/ui/Button';
import { Card } from '../components/ui/Card';
import { ApiError, apiClient, type ApiClient } from '../services/api';
import type { LoginOption } from '../types';

interface LoginPageProps {
  onSignIn: (employeeCode: string) => Promise<void>;
  sessionMessage?: string | null;
  client?: ApiClient;
}

export function LoginPage({
  onSignIn,
  sessionMessage = null,
  client = apiClient,
}: LoginPageProps) {
  const [employees, setEmployees] = useState<LoginOption[]>([]);
  const [selectedCode, setSelectedCode] = useState('');
  const [isLoadingList, setIsLoadingList] = useState(true);
  const [listError, setListError] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [loginError, setLoginError] = useState<string | null>(null);

  const fetchEmployees = useCallback(async () => {
    setIsLoadingList(true);
    setListError(null);
    try {
      const list = await client.listEmployees();
      setEmployees(list);
    } catch (err: unknown) {
      const message =
        err instanceof ApiError
          ? err.message
          : 'Unable to load employee profiles. Please try again.';
      setListError(message);
    } finally {
      setIsLoadingList(false);
    }
  }, [client]);

  useEffect(() => {
    void fetchEmployees();
  }, [fetchEmployees]);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!selectedCode || isSubmitting) {
      return;
    }

    setIsSubmitting(true);
    setLoginError(null);
    try {
      await onSignIn(selectedCode);
    } catch (err: unknown) {
      const message =
        err instanceof ApiError
          ? err.message
          : 'Unable to sign in. Please try again.';
      setLoginError(message);
      setIsSubmitting(false);
    }
  }

  return (
    <main className="min-h-screen bg-canvas text-ink flex items-center justify-center px-4 py-8">
      <Card className="w-full max-w-[440px] p-6 sm:p-8">
        <div className="flex flex-col items-center text-center">
          <div
            aria-hidden="true"
            className="w-11 h-11 rounded-xl bg-accent text-accent-ink flex items-center justify-center text-lg font-semibold select-none mb-5"
          >
            A
          </div>
          <h1 className="text-2xl font-semibold tracking-tight text-ink">
            Sign in to Acme People
          </h1>
          <p className="mt-2 text-sm text-muted leading-relaxed">
            Select a fictional employee profile to start an authenticated session.
          </p>
        </div>

        {sessionMessage && (
          <div
            role="status"
            className="mt-5 px-3.5 py-2.5 rounded-xl bg-subtle border border-border text-xs sm:text-sm text-ink text-center"
          >
            {sessionMessage}
          </div>
        )}

        <form onSubmit={handleSubmit} className="mt-6 space-y-4">
          <div className="space-y-1.5">
            <label
              htmlFor="employee-account"
              className="block text-xs font-medium text-ink"
            >
              Employee Account
            </label>

            {isLoadingList ? (
              <div
                aria-label="Loading employee profiles"
                className="h-11 w-full rounded-xl bg-subtle animate-pulse"
              />
            ) : listError ? (
              <div className="p-3 rounded-xl bg-subtle border border-border flex items-center justify-between gap-3">
                <p className="text-xs text-rejected-ink">{listError}</p>
                <Button
                  variant="outline"
                  size="sm"
                  onClick={() => void fetchEmployees()}
                >
                  Retry
                </Button>
              </div>
            ) : (
              <div className="relative">
                <select
                  id="employee-account"
                  value={selectedCode}
                  onChange={(e) => {
                    setSelectedCode(e.target.value);
                    setLoginError(null);
                  }}
                  disabled={isSubmitting}
                  className="w-full h-11 pl-3.5 pr-10 rounded-xl bg-surface border border-border text-sm text-ink appearance-none focus:outline-none focus:ring-2 focus:ring-ink/25 disabled:opacity-55"
                >
                  <option value="">Select an employee...</option>
                  {employees.map((emp) => (
                    <option key={emp.employee_code} value={emp.employee_code}>
                      {emp.name} · EMP-{emp.employee_code}
                    </option>
                  ))}
                </select>
                <svg
                  className="w-4 h-4 text-muted pointer-events-none absolute right-3.5 top-1/2 -translate-y-1/2"
                  viewBox="0 0 24 24"
                  fill="none"
                  stroke="currentColor"
                  strokeWidth="2"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  aria-hidden="true"
                >
                  <path d="M6 9l6 6 6-6" />
                </svg>
              </div>
            )}
          </div>

          {loginError && (
            <p role="alert" className="text-xs text-rejected-ink">
              {loginError}
            </p>
          )}

          <Button
            type="submit"
            variant="primary"
            className="w-full h-11"
            disabled={!selectedCode || isLoadingList || Boolean(listError)}
            isLoading={isSubmitting}
          >
            Continue to Workspace
          </Button>
        </form>

        <p className="mt-5 text-center text-xs text-muted">
          Secure session · Read-only data access
        </p>
      </Card>
    </main>
  );
}
