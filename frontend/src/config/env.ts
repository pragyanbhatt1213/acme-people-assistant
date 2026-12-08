export type ApiMode = 'mock' | 'http';

export interface AppEnv {
  apiMode: ApiMode;
  apiBase: string;
}

function resolveApiMode(raw: string | undefined, isDev: boolean): ApiMode {
  return isDev && raw === 'mock' ? 'mock' : 'http';
}

function resolveApiBase(raw: string | undefined): string {
  const trimmed = raw?.trim();
  if (!trimmed) {
    return '/api/v1';
  }
  return trimmed.endsWith('/') ? trimmed.slice(0, -1) : trimmed;
}

export const env: AppEnv = {
  apiMode: resolveApiMode(import.meta.env.VITE_API_MODE, import.meta.env.DEV),
  apiBase: resolveApiBase(import.meta.env.VITE_API_BASE),
};
