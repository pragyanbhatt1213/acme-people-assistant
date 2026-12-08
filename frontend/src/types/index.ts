import type { z } from 'zod';
import type {
  BalanceDataSchema,
  BalanceItemSchema,
  BalanceTotalsSchema,
  EmployeeSummarySchema,
  EnvelopeSchema,
  EnvelopeStatusSchema,
  HistoryDataSchema,
  HistoryItemSchema,
  HistoryStatusSchema,
  LoginOptionSchema,
  LoginResponseSchema,
  MeResponseSchema,
  PolicyDataSchema,
  ProfileDataSchema,
  SessionDataSchema,
  WidgetSchema,
} from '../schemas/api';

export type LoginOption = z.infer<typeof LoginOptionSchema>;
export type EmployeeSummary = z.infer<typeof EmployeeSummarySchema>;
export type LoginResponse = z.infer<typeof LoginResponseSchema>;
export type MeResponse = z.infer<typeof MeResponseSchema>;
export type ProfileData = z.infer<typeof ProfileDataSchema>;
export type BalanceItem = z.infer<typeof BalanceItemSchema>;
export type BalanceTotals = z.infer<typeof BalanceTotalsSchema>;
export type BalanceData = z.infer<typeof BalanceDataSchema>;
export type HistoryStatus = z.infer<typeof HistoryStatusSchema>;
export type HistoryItem = z.infer<typeof HistoryItemSchema>;
export type HistoryData = z.infer<typeof HistoryDataSchema>;
export type PolicyData = z.infer<typeof PolicyDataSchema>;
export type Widget = z.infer<typeof WidgetSchema>;
export type EnvelopeStatus = z.infer<typeof EnvelopeStatusSchema>;
export type Envelope = z.infer<typeof EnvelopeSchema>;
export type SessionData = z.infer<typeof SessionDataSchema>;

export type ChatAction = 'profile' | 'balance' | 'history';
export type ModelPreference = 'primary' | 'alternate';

export type ChatPayload =
  | { message: string; modelPreference?: ModelPreference }
  | { action: ChatAction };

export interface QuickAction {
  id: string;
  label: string;
  payload: ChatPayload;
}

export interface ChatErrorInfo {
  code: string;
  message: string;
  retryable: boolean;
  retryAfterSeconds?: number;
  retryPayload?: ChatPayload;
  alternatePayload?: ChatPayload;
}

export type ChatMessage =
  | {
      id: string;
      role: 'user';
      text: string;
    }
  | {
      id: string;
      role: 'assistant';
      envelope: Envelope;
      retryPayload?: ChatPayload;
    }
  | {
      id: string;
      role: 'error';
      error: ChatErrorInfo;
    };
