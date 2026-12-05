/**
 * Optional bearer-token handling.
 *
 * The current backend has no authentication, so nothing here fires today. The
 * API client attaches a token when one is set, and any 401/403 response asks
 * the UI (AccessDialog) for one. When real auth is added to the backend, this
 * is the only module that needs to learn about it.
 */
const STORAGE_KEY = "marginalia.token";

function readStored(): string | null {
  try {
    return sessionStorage.getItem(STORAGE_KEY);
  } catch {
    return null;
  }
}

let token: string | null = readStored() ?? (import.meta.env.VITE_API_TOKEN || null);
const listeners = new Set<() => void>();

export function getToken(): string | null {
  return token;
}

export function setToken(value: string | null): void {
  token = value && value.trim() ? value.trim() : null;
  try {
    if (token) sessionStorage.setItem(STORAGE_KEY, token);
    else sessionStorage.removeItem(STORAGE_KEY);
  } catch {
    /* storage unavailable: keep the token in memory only */
  }
}

export function authHeaders(): Record<string, string> {
  return token ? { Authorization: `Bearer ${token}` } : {};
}

export function onAuthRequired(listener: () => void): () => void {
  listeners.add(listener);
  return () => listeners.delete(listener);
}

export function notifyAuthRequired(): void {
  listeners.forEach((listener) => listener());
}
