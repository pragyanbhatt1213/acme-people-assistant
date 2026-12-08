import '@testing-library/jest-dom/vitest';
import { cleanup, render, screen } from '@testing-library/react';
import { afterEach, describe, expect, it } from 'vitest';
import { AssistantMessage } from '../chat/AssistantMessage';
import { WidgetRenderer } from './WidgetRenderer';

afterEach(cleanup);

describe('WidgetRenderer & XSS safety', () => {
  it('renders WidgetFallback for malformed widget while keeping assistant message visible', () => {
    render(
      <AssistantMessage
        envelope={{
          request_id: 'req_bad',
          status: 'success',
          code: null,
          message: 'Here is your 2026 leave balance summary.',
          widget: { type: 'leave_balance', data: { broken: true } },
          retryable: false,
          retry_after_seconds: null,
        }}
      />,
    );

    expect(
      screen.getByText('Here is your 2026 leave balance summary.'),
    ).toBeInTheDocument();
    expect(
      screen.getByText("This card couldn't be displayed."),
    ).toBeInTheDocument();
  });

  it('renders WidgetFallback directly when WidgetRenderer receives invalid data', () => {
    render(<WidgetRenderer widget={{ type: 'unknown_widget', data: {} }} />);
    expect(
      screen.getByText("This card couldn't be displayed."),
    ).toBeInTheDocument();
  });

  it('renders HTML-like payloads in message and policy content as literal text without creating DOM elements', () => {
    const xssPayload = '<img src=x onerror=alert(1)>';
    const { container } = render(
      <AssistantMessage
        envelope={{
          request_id: 'req_xss',
          status: 'success',
          code: null,
          message: `Policy note: ${xssPayload}`,
          widget: {
            type: 'policy_reference',
            data: {
              sections: [
                {
                  section_id: 'XSS_TEST',
                  title: 'Leave rules',
                  content: xssPayload,
                  version: '1.0',
                  effective_from: '2026-01-01',
                },
              ],
            },
          },
          retryable: false,
          retry_after_seconds: null,
        }}
      />,
    );

    expect(container.querySelector('img')).toBeNull();
    expect(screen.getByText(`Policy note: ${xssPayload}`)).toBeInTheDocument();
    expect(screen.getByText(xssPayload)).toBeInTheDocument();
  });

  it('renders contract-shaped policy sections with their exact content and version', () => {
    render(
      <AssistantMessage
        envelope={{
          request_id: 'req_policy',
          status: 'success',
          code: null,
          message: 'Here is what the Acme leave policy says:',
          widget: {
            type: 'policy_reference',
            data: {
              sections: [
                {
                  section_id: 'CASUAL_QUOTA',
                  title: 'Casual leave entitlement',
                  content: 'Each employee receives 8 Casual leave days per year.',
                  version: '1.0',
                  effective_from: '2026-01-01',
                },
              ],
            },
          },
          retryable: false,
          retry_after_seconds: null,
        }}
      />,
    );

    expect(
      screen.getByText('Each employee receives 8 Casual leave days per year.'),
    ).toBeInTheDocument();
    expect(
      screen.getByText('Source: Acme Leave Policy · Casual leave entitlement · v1.0'),
    ).toBeInTheDocument();
  });
});
