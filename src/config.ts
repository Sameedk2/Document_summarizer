export const APP_NAME = "Marginalia";

export const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL ?? "").replace(/\/$/, "");

const parsedLimit = Number(import.meta.env.VITE_MAX_UPLOAD_MB);
export const MAX_UPLOAD_MB = Number.isFinite(parsedLimit) && parsedLimit > 0 ? parsedLimit : 10;
export const MAX_UPLOAD_BYTES = MAX_UPLOAD_MB * 1024 * 1024;

/** Extensions the backend accepts (it re-checks type and content on its side). */
export const ACCEPTED_EXTENSIONS = [".pdf", ".docx", ".txt", ".md", ".markdown"] as const;
export const ACCEPT_ATTRIBUTE = ACCEPTED_EXTENSIONS.join(",");

export const TIMEOUTS = {
  default: 30_000,
  upload: 120_000,
  /** Summarization is synchronous on the backend and can take a while on long documents. */
  summarize: 240_000,
} as const;
