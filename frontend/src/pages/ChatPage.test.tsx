import '@testing-library/jest-dom/vitest';
import {
  act,
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
} from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { ApiError, type ApiClient } from '../services/api';
import { ChatPage } from './ChatPage';

afterEach(() => {
  cleanup();
  vi.useRealTimers();
});

function createStubClient(overrides: Partial<ApiClient> = {}): ApiClient {
  return {
    listEmployees: vi.fn().mockResolvedValue([]),
    login: vi.fn(),
    logout: vi.fn().mockResolvedValue(undefined),
    me: vi.fn(),
    chat: vi.fn().mockResolvedValue({
      request_id: 'req_1',
      status: 'clarify',
      code: 'CLARIFY',
      message: 'How can I help?',
      widget: null,
      retryable: false,
      retry_after_seconds: null,
    }),
    ...overrides,
  };
}

const TEST_EMPLOYEE = {
  employee_code: '1001',
  name: 'Alex Morgan',
  first_name: 'Alex',
};

describe('ChatPage', () => {
  it('sends the exact quick-action payload when clicking a chip', async () => {
    const user = userEvent.setup();
    const chatMock = vi.fn().mockResolvedValue({
      request_id: 'req_profile',
      status: 'success',
      code: null,
      message: 'Here are your details, Alex.',
      widget: {
        type: 'employee_profile',
        data: {
          employee_code: '1001',
          name: 'Alex Morgan',
          department: 'Product Engineering',
          designation: 'Senior Frontend Engineer',
          manager_name: 'Priya Sharma',
          join_date: '2022-03-14',
          location: 'San Francisco',
        },
      },
      retryable: false,
      retry_after_seconds: null,
    });

    const client = createStubClient({ chat: chatMock });

    render(
      <ChatPage
        employee={TEST_EMPLOYEE}
        theme="light"
        onToggleTheme={vi.fn()}
        onSignOut={vi.fn().mockResolvedValue(undefined)}
        onUnauthorized={vi.fn()}
        client={client}
      />,
    );

    await user.click(screen.getByRole('button', { name: 'My profile' }));

    expect(chatMock).toHaveBeenCalledTimes(1);
    expect(chatMock).toHaveBeenCalledWith({ action: 'profile' });
    expect(await screen.findByText('Your Profile')).toBeInTheDocument();
  });

  it('shows Retry on retryable error and resends identical payload without duplicate user bubble', async () => {
    const user = userEvent.setup();
    const chatMock = vi
      .fn()
      .mockRejectedValueOnce(
        new ApiError({
          status: 503,
          code: 'LLM_UNAVAILABLE',
          message: 'Temporary error. Please retry.',
          retryable: true,
        }),
      )
      .mockResolvedValueOnce({
        request_id: 'req_ok',
        status: 'success',
        code: null,
        message: 'Recovered successfully.',
        widget: null,
        retryable: false,
        retry_after_seconds: null,
      });

    const client = createStubClient({ chat: chatMock });

    render(
      <ChatPage
        employee={TEST_EMPLOYEE}
        theme="light"
        onToggleTheme={vi.fn()}
        onSignOut={vi.fn().mockResolvedValue(undefined)}
        onUnauthorized={vi.fn()}
        client={client}
      />,
    );

    const input = screen.getByPlaceholderText(
      'Ask about your profile, leave balance, or policy...',
    );
    await user.type(input, 'Check my balance{Enter}');

    expect(
      await screen.findByText('Temporary error. Please retry.'),
    ).toBeInTheDocument();
    expect(screen.getAllByText('Check my balance')).toHaveLength(1);

    await user.click(screen.getByRole('button', { name: 'Retry' }));

    expect(await screen.findByText('Recovered successfully.')).toBeInTheDocument();
    expect(chatMock).toHaveBeenCalledTimes(2);
    expect(chatMock).toHaveBeenNthCalledWith(1, { message: 'Check my balance' });
    expect(chatMock).toHaveBeenNthCalledWith(2, { message: 'Check my balance' });
    expect(screen.getAllByText('Check my balance')).toHaveLength(1);
  });

  it('lets the user retry a timed-out message with the alternate model', async () => {
    const user = userEvent.setup();
    const chatMock = vi
      .fn()
      .mockRejectedValueOnce(
        new ApiError({
          status: 0,
          code: 'REQUEST_TIMEOUT',
          message: 'The assistant is temporarily unavailable. Please try again in a moment.',
          retryable: true,
        }),
      )
      .mockResolvedValueOnce({
        request_id: 'req_alternate',
        status: 'success',
        code: null,
        message: 'Recovered with the alternate model.',
        widget: null,
        retryable: false,
        retry_after_seconds: null,
      });

    render(
      <ChatPage
        employee={TEST_EMPLOYEE}
        theme="light"
        onToggleTheme={vi.fn()}
        onSignOut={vi.fn().mockResolvedValue(undefined)}
        onUnauthorized={vi.fn()}
        client={createStubClient({ chat: chatMock })}
      />,
    );

    const input = screen.getByPlaceholderText(
      'Ask about your profile, leave balance, or policy...',
    );
    await user.type(input, 'How many sick leaves can I take?{Enter}');
    expect(await screen.findByRole('button', { name: 'Try other model' })).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: 'Try other model' }));

    expect(await screen.findByText('Recovered with the alternate model.')).toBeInTheDocument();
    expect(chatMock).toHaveBeenNthCalledWith(2, {
      message: 'How many sick leaves can I take?',
      modelPreference: 'alternate',
    });
    expect(screen.getAllByText('How many sick leaves can I take?')).toHaveLength(1);
  });

  it('disables input and counts down on 429 rate limit until 0', async () => {
    vi.useFakeTimers();

    const chatMock = vi.fn().mockRejectedValueOnce(
      new ApiError({
        status: 429,
        code: 'RATE_LIMITED',
        message: 'Too many requests.',
        retryable: true,
        retryAfterSeconds: 3,
      }),
    );

    const client = createStubClient({ chat: chatMock });

    render(
      <ChatPage
        employee={TEST_EMPLOYEE}
        theme="light"
        onToggleTheme={vi.fn()}
        onSignOut={vi.fn().mockResolvedValue(undefined)}
        onUnauthorized={vi.fn()}
        client={client}
      />,
    );

    const input = screen.getByPlaceholderText(
      'Ask about your profile, leave balance, or policy...',
    );
    fireEvent.change(input, { target: { value: 'Hello' } });
    fireEvent.submit(input.closest('form')!);

    await act(async () => {
      await Promise.resolve();
    });

    expect(
      screen.getByText(
        "You're sending messages too quickly. Please wait 3 seconds.",
      ),
    ).toBeInTheDocument();
    expect(input).toBeDisabled();

    await act(async () => {
      vi.advanceTimersByTime(1000);
    });
    expect(
      screen.getByText(
        "You're sending messages too quickly. Please wait 2 seconds.",
      ),
    ).toBeInTheDocument();
    expect(input).toBeDisabled();

    await act(async () => {
      vi.advanceTimersByTime(2000);
    });
    expect(input).not.toBeDisabled();
    expect(
      screen.queryByText(/You're sending messages too quickly/),
    ).not.toBeInTheDocument();
  });

  it('calls onUnauthorized to return to login on HTTP 401', async () => {
    const user = userEvent.setup();
    const onUnauthorized = vi.fn();
    const chatMock = vi.fn().mockRejectedValueOnce(
      new ApiError({
        status: 401,
        code: 'UNAUTHENTICATED',
        message: 'Your session has expired. Please sign in again.',
        retryable: false,
      }),
    );

    const client = createStubClient({ chat: chatMock });

    render(
      <ChatPage
        employee={TEST_EMPLOYEE}
        theme="light"
        onToggleTheme={vi.fn()}
        onSignOut={vi.fn().mockResolvedValue(undefined)}
        onUnauthorized={onUnauthorized}
        client={client}
      />,
    );

    await user.click(screen.getByRole('button', { name: 'My leave balance' }));

    await waitFor(() => {
      expect(onUnauthorized).toHaveBeenCalledWith(
        'Your session has expired. Please sign in again.',
      );
    });
  });
});
