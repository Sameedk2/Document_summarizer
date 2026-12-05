import { MAX_UPLOAD_MB } from "@/config";

export interface FieldIssue {
  location: string;
  message: string;
}

export interface ApiErrorInit {
  status: number;
  code: string;
  message: string;
  requestId?: string | null;
  details?: FieldIssue[];
  retryAfterSeconds?: number | null;
}

/** Every failed API call surfaces as an ApiError, whatever the cause. */
export class ApiError extends Error {
  readonly status: number;
  readonly code: string;
  readonly requestId: string | null;
  readonly details: FieldIssue[];
  readonly retryAfterSeconds: number | null;

  constructor(init: ApiErrorInit) {
    super(init.message);
    this.name = "ApiError";
    this.status = init.status;
    this.code = init.code;
    this.requestId = init.requestId ?? null;
    this.details = init.details ?? [];
    this.retryAfterSeconds = init.retryAfterSeconds ?? null;
  }
}

export interface ErrorCopy {
  title: string;
  hint: string;
}

const COPY: Record<string, ErrorCopy> = {
  UNSUPPORTED_FILE_TYPE: {
    title: "This file type is not supported",
    hint: "Upload a PDF, a Word document (.docx), a plain text file, or a Markdown file.",
  },
  MIME_TYPE_MISMATCH: {
    title: "The file type does not match its extension",
    hint: "Export the file again in its real format, then upload it.",
  },
  DOCUMENT_TOO_LARGE: {
    title: "The file is too large",
    hint: `Files can be up to ${MAX_UPLOAD_MB} MB. Split the document or compress its images, then upload it again.`,
  },
  EMPTY_FILE: { title: "The file is empty", hint: "Choose a file that contains text." },
  INVALID_FILE_CONTENT: {
    title: "The file contents do not match its type",
    hint: "The file may be renamed or damaged. Open it on your computer to check, then export it again.",
  },
  CORRUPT_DOCUMENT: {
    title: "The document could not be read",
    hint: "The file looks damaged. Re-save or export it from the original application.",
  },
  DOCUMENT_ENCRYPTED: {
    title: "The document is password protected",
    hint: "Remove the password, then upload it again.",
  },
  TEXT_EXTRACTION_FAILED: {
    title: "Text could not be extracted",
    hint: "Export the document as PDF or plain text and upload that version.",
  },
  EMPTY_DOCUMENT: {
    title: "No readable text was found",
    hint: "Scanned and image-only documents are not supported yet. Upload a version with selectable text.",
  },
  DOCUMENT_TOO_LONG: {
    title: "The document is too long to process",
    hint: "Upload a shorter section of the document.",
  },
  INVALID_DOCUMENT_ID: {
    title: "That document link is not valid",
    hint: "Check the address, or open the document from your library.",
  },
  DOCUMENT_NOT_FOUND: {
    title: "Document not found",
    hint: "The server may have restarted since you uploaded it, or the link is wrong. Upload the file again.",
  },
  SUMMARY_NOT_FOUND: {
    title: "No summary yet",
    hint: "Choose your settings and generate one.",
  },
  PROCESSING_IN_PROGRESS: {
    title: "This document is already being summarized",
    hint: "Wait for the current run to finish.",
  },
  VALIDATION_ERROR: {
    title: "Some settings are not valid",
    hint: "Check the highlighted options and try again.",
  },
  RATE_LIMIT_EXCEEDED: {
    title: "Too many requests",
    hint: "Wait a moment, then try again.",
  },
  CONFIGURATION_ERROR: {
    title: "Summarization is not set up on the server",
    hint: "The backend needs an xAI API key. Set XAI_API_KEY and restart it.",
  },
  AI_PROVIDER_ERROR: {
    title: "The AI provider returned an error",
    hint: "This is usually temporary. Try again in a moment.",
  },
  AI_TIMEOUT: {
    title: "The AI provider took too long to respond",
    hint: "Try again, or choose a shorter summary length.",
  },
  AI_RATE_LIMITED: {
    title: "The AI provider is busy",
    hint: "Try again in a minute.",
  },
  AI_RESPONSE_INVALID: {
    title: "The model returned an answer that could not be used",
    hint: "Try again. If it keeps happening, change the style or length.",
  },
  NETWORK_ERROR: {
    title: "Cannot reach the server",
    hint: "Check that the backend is running and that you are online.",
  },
  SERVICE_UNREACHABLE: {
    title: "The server did not respond",
    hint: "Check that the backend is running, then try again.",
  },
  CLIENT_TIMEOUT: {
    title: "The request took too long",
    hint: "The server may still be working. Reload this page in a minute to check.",
  },
  INVALID_RESPONSE: {
    title: "The server sent an unexpected response",
    hint: "Try again. If it keeps happening, check the backend logs.",
  },
  UNAUTHORIZED: {
    title: "Access is required",
    hint: "Enter an access token to continue.",
  },
  FORBIDDEN: {
    title: "Access was denied",
    hint: "Your token does not allow this action.",
  },
  INTERNAL_ERROR: {
    title: "The server hit an unexpected problem",
    hint: "Try again. If it keeps happening, quote the request ID below to the administrator.",
  },
};

const FALLBACK: ErrorCopy = {
  title: "Something went wrong",
  hint: "Try again. If it keeps happening, quote the request ID below to the administrator.",
};

export interface ErrorView extends ErrorCopy {
  code: string;
  requestId: string | null;
  retryAfterSeconds: number | null;
  issues: FieldIssue[];
}

export function describeError(error: unknown): ErrorView {
  if (error instanceof ApiError) {
    const copy = COPY[error.code] ?? FALLBACK;
    return {
      ...copy,
      code: error.code,
      requestId: error.requestId,
      retryAfterSeconds: error.retryAfterSeconds,
      issues: error.details,
    };
  }
  return { ...FALLBACK, code: "UNKNOWN", requestId: null, retryAfterSeconds: null, issues: [] };
}

export function isNotFound(error: unknown): boolean {
  return (
    error instanceof ApiError &&
    (error.code === "DOCUMENT_NOT_FOUND" || error.code === "INVALID_DOCUMENT_ID")
  );
}
