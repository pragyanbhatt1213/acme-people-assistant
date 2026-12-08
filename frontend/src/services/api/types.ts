import type {
  ChatPayload,
  Envelope,
  LoginOption,
  LoginResponse,
  MeResponse,
} from '../../types';

export interface ApiErrorInit {
  status: number;
  code: string;
  message: string;
  retryable: boolean;
  retryAfterSeconds?: number;
}

export class ApiError extends Error {
  public readonly status: number;
  public readonly code: string;
  public readonly retryable: boolean;
  public readonly retryAfterSeconds?: number;

  constructor(init: ApiErrorInit) {
    super(init.message);
    this.name = 'ApiError';
    this.status = init.status;
    this.code = init.code;
    this.retryable = init.retryable;
    this.retryAfterSeconds = init.retryAfterSeconds;
  }
}

export interface ApiClient {
  listEmployees(): Promise<LoginOption[]>;
  login(employeeCode: string): Promise<LoginResponse>;
  logout(): Promise<void>;
  me(): Promise<MeResponse>;
  chat(payload: ChatPayload): Promise<Envelope>;
}
