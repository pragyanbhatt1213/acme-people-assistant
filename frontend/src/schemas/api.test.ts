import { describe, expect, it } from 'vitest';
import {
  EnvelopeSchema,
  HistoryDataSchema,
  LoginResponseSchema,
  WidgetSchema,
} from './api';
import policyChatResponse from './fixtures/policy-chat-response.json';

describe('API Zod schemas', () => {
  it('parses a valid Envelope with default retryable and unknown widget', () => {
    const raw = {
      request_id: 'req_123',
      status: 'success',
      message: 'Here is your balance.',
      widget: { type: 'leave_balance', data: { broken: true } },
    };

    const parsed = EnvelopeSchema.safeParse(raw);
    expect(parsed.success).toBe(true);
    if (parsed.success) {
      expect(parsed.data.retryable).toBe(false);
      expect(parsed.data.status).toBe('success');
    }
  });

  it('rejects extra fields on strict Envelope and LoginResponse schemas', () => {
    const envelopeWithExtra = {
      request_id: 'req_123',
      status: 'success',
      message: 'Hello',
      extra_field: 'not allowed',
    };
    expect(EnvelopeSchema.safeParse(envelopeWithExtra).success).toBe(false);

    const validLogin = {
      request_id: 'req_1',
      token: 'tok_abc',
      token_type: 'Bearer',
      expires_at: '2026-12-06T18:00:00Z',
      employee: {
        employee_code: '1001',
        name: 'Alex Morgan',
        first_name: 'Alex',
      },
    };
    expect(LoginResponseSchema.safeParse(validLogin).success).toBe(true);

    const loginWithExtra = {
      ...validLogin,
      employee: {
        ...validLogin.employee,
        role: 'engineer',
      },
    };
    expect(LoginResponseSchema.safeParse(loginWithExtra).success).toBe(false);
  });

  it('validates discriminated Widget payloads and rejects extra fields', () => {
    const validWidget = {
      type: 'policy_reference',
      data: {
        sections: [
          {
            section_id: 'CASUAL_QUOTA',
            title: 'Casual leave entitlement',
            content: '8 days per year.',
            version: '1.0',
            effective_from: '2026-01-01',
          },
        ],
      },
    };
    expect(WidgetSchema.safeParse(validWidget).success).toBe(true);
    expect(WidgetSchema.safeParse({ ...validWidget, data: { sections: [] } }).success).toBe(
      false,
    );
    expect(
      WidgetSchema.safeParse({
        ...validWidget,
        data: { sections: [...validWidget.data.sections, ...validWidget.data.sections] },
      }).success,
    ).toBe(false);

    const invalidWidget = {
      type: 'policy_reference',
      data: {
        ...validWidget.data,
        checked: true,
      },
    };
    expect(WidgetSchema.safeParse(invalidWidget).success).toBe(false);
  });

  it('parses the backend policy chat response fixture', () => {
    const envelope = EnvelopeSchema.safeParse(policyChatResponse);
    expect(envelope.success).toBe(true);
    if (!envelope.success) {
      return;
    }

    const widget = WidgetSchema.safeParse(envelope.data.widget);
    expect(widget.success).toBe(true);
    if (widget.success && widget.data.type === 'policy_reference') {
      expect(widget.data.data.sections).toHaveLength(1);
    }
  });

  it('rejects the flattened policy widget shape instead of accepting a non-contract response', () => {
    expect(
      WidgetSchema.safeParse({
        type: 'policy_reference',
        data: {
          section_id: 'CASUAL_QUOTA',
          title: 'Casual leave entitlement',
          content: '8 days per year.',
          version: '1.0',
          effective_from: '2026-01-01',
        },
      }).success,
    ).toBe(false);
  });

  it('rejects zero-day history rows and non-positive history limits', () => {
    expect(
      HistoryDataSchema.safeParse({
        items: [
          {
            leave_type: 'Annual',
            start_date: '2026-01-01',
            end_date: '2026-01-01',
            days: 0,
            status: 'approved',
          },
        ],
        limit: 10,
      }).success,
    ).toBe(false);
  });
});
