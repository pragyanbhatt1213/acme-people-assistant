import { SessionDataSchema } from '../schemas/api';
import type { SessionData } from '../types';

const SESSION_STORAGE_KEY = 'acme.session';

let memorySession: SessionData | null = null;

export function isSessionExpired(expiresAt: string, nowMs = Date.now()): boolean {
  const parsed = Date.parse(expiresAt);
  if (Number.isNaN(parsed)) {
    return true;
  }
  return parsed <= nowMs;
}

export function getSession(): SessionData | null {
  if (memorySession) {
    if (isSessionExpired(memorySession.expires_at)) {
      clearSession();
      return null;
    }
    return memorySession;
  }

  try {
    const raw = window.sessionStorage.getItem(SESSION_STORAGE_KEY);
    if (!raw) {
      return null;
    }
    const parsedJson: unknown = JSON.parse(raw);
    const result = SessionDataSchema.safeParse(parsedJson);
    if (!result.success || isSessionExpired(result.data.expires_at)) {
      clearSession();
      return null;
    }
    memorySession = result.data;
    return result.data;
  } catch {
    clearSession();
    return null;
  }
}

export function setSession(session: SessionData): void {
  memorySession = session;
  try {
    window.sessionStorage.setItem(SESSION_STORAGE_KEY, JSON.stringify(session));
  } catch {
    // Keep in-memory session even if sessionStorage is unavailable.
  }
}

export function clearSession(): void {
  memorySession = null;
  try {
    window.sessionStorage.removeItem(SESSION_STORAGE_KEY);
  } catch {
    // Ignore storage errors on cleanup.
  }
}
