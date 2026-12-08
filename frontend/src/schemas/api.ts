import { z } from 'zod';

const CalendarDateSchema = z.string().regex(/^\d{4}-\d{2}-\d{2}$/);

export const LoginOptionSchema = z
  .object({
    employee_code: z.string(),
    name: z.string(),
  })
  .strict();

export const LoginOptionListSchema = z.array(LoginOptionSchema);

export const EmployeeSummarySchema = z
  .object({
    employee_code: z.string(),
    name: z.string(),
    first_name: z.string(),
  })
  .strict();

export const LoginResponseSchema = z
  .object({
    request_id: z.string(),
    token: z.string(),
    token_type: z.literal('Bearer'),
    expires_at: z.string().datetime({ offset: true }),
    employee: EmployeeSummarySchema,
  })
  .strict();

export const MeResponseSchema = z
  .object({
    request_id: z.string(),
    employee: EmployeeSummarySchema,
  })
  .strict();

export const ProfileDataSchema = z
  .object({
    employee_code: z.string(),
    name: z.string(),
    department: z.string(),
    designation: z.string(),
    manager_name: z.string().nullable(),
    join_date: CalendarDateSchema,
    location: z.string(),
  })
  .strict();

export const BalanceItemSchema = z
  .object({
    leave_type: z.string(),
    allocated: z.number().int().min(0),
    used: z.number().int().min(0),
    remaining: z.number().int().min(0),
    pending: z.number().int().min(0),
  })
  .strict();

export const BalanceTotalsSchema = z
  .object({
    allocated: z.number().int().min(0),
    used: z.number().int().min(0),
    remaining: z.number().int().min(0),
  })
  .strict();

export const BalanceDataSchema = z
  .object({
    year: z.number().int(),
    items: z.array(BalanceItemSchema),
    totals: BalanceTotalsSchema.nullable(),
    totals_complete: z.boolean(),
    unavailable_types: z.array(z.string()),
  })
  .strict();

export const HistoryStatusSchema = z.enum(['approved', 'pending', 'rejected']);

export const HistoryItemSchema = z
  .object({
    leave_type: z.string(),
    start_date: CalendarDateSchema,
    end_date: CalendarDateSchema,
    days: z.number().int().positive(),
    status: HistoryStatusSchema,
  })
  .strict();

export const HistoryDataSchema = z
  .object({
    items: z.array(HistoryItemSchema),
    limit: z.number().int().positive(),
  })
  .strict();

export const PolicySectionItemSchema = z
  .object({
    section_id: z.string(),
    title: z.string(),
    content: z.string(),
    version: z.string(),
    effective_from: CalendarDateSchema,
  })
  .strict();

export const PolicyDataSchema = z
  .object({
    sections: z.array(PolicySectionItemSchema).length(1),
  })
  .strict();

export const WidgetSchema = z.discriminatedUnion('type', [
  z
    .object({
      type: z.literal('employee_profile'),
      data: ProfileDataSchema,
    })
    .strict(),
  z
    .object({
      type: z.literal('leave_balance'),
      data: BalanceDataSchema,
    })
    .strict(),
  z
    .object({
      type: z.literal('leave_history'),
      data: HistoryDataSchema,
    })
    .strict(),
  z
    .object({
      type: z.literal('policy_reference'),
      data: PolicyDataSchema,
    })
    .strict(),
]);

export const EnvelopeStatusSchema = z.enum([
  'success',
  'not_found',
  'refusal',
  'out_of_scope',
  'clarify',
  'error',
]);

export const EnvelopeSchema = z
  .object({
    request_id: z.string(),
    status: EnvelopeStatusSchema,
    code: z.string().nullish(),
    message: z.string(),
    widget: z.unknown().nullish(),
    retryable: z.boolean().default(false),
    retry_after_seconds: z.number().int().nullish(),
  })
  .strict();

export const SessionDataSchema = z
  .object({
    token: z.string(),
    expires_at: z.string().datetime({ offset: true }),
    employee: EmployeeSummarySchema,
  })
  .strict();
