import { API_BASE_URL, TIMEOUTS } from "@/config";
import { authHeaders, notifyAuthRequired } from "@/lib/auth";
import { ApiError, type FieldIssue } from "./errors";

interface Envelope {
  error?: {
    code?: unknown;
    message?: unknown;
    request_id?: unknown;
    details?: unknown;
  };
}

function toIssues(value: unknown): FieldIssue[] {
  if (!Array.isArray(value)) return [];
  return value
    .filter((item): item is Record<string, unknown> => typeof item === "object" && item !== null)
    .map((item) => ({ location: String(item.location ?? ""), message: String(item.message ?? "") }));
}

/** Turns an HTTP error (the backend's {"error": {...}} envelope or anything else) into an ApiError. */
export function buildApiError(
  status: number,
  bodyText: string,
  headers: { requestId: string | null; retryAfter: string | null },
): ApiError {
  let envelope: Envelope["error"];
  try {
    envelope = (JSON.parse(bodyText) as Envelope).error;
  } catch {
    envelope = undefined;
  }

  const retryAfter = headers.retryAfter ? Number(headers.retryAfter) : NaN;
  const retryAfterSeconds = Number.isFinite(retryAfter) ? retryAfter : null;

  if (envelope && typeof envelope.code === "string") {
    return new ApiError({
      status,
      code: envelope.code,
      message: typeof envelope.message === "string" ? envelope.message : envelope.code,
      requestId: typeof envelope.request_id === "string" ? envelope.request_id : headers.requestId,
      details: toIssues(envelope.details),
      retryAfterSeconds,
    });
  }

  // No envelope: the response did not come from the API (proxy error, gateway, auth layer).
  const code =
    status === 401 ? "UNAUTHORIZED" : status === 403 ? "FORBIDDEN" : status >= 500 ? "SERVICE_UNREACHABLE" : "HTTP_ERROR";
  return new ApiError({
    status,
    code,
    message: `Request failed with status ${status}`,
    requestId: headers.requestId,
    retryAfterSeconds,
  });
}

function reportAuth(error: ApiError): ApiError {
  if (error.status === 401 || error.status === 403) notifyAuthRequired();
  return error;
}

const networkError = () =>
  new ApiError({ status: 0, code: "NETWORK_ERROR", message: "Network request failed" });
const timeoutError = () =>
  new ApiError({ status: 0, code: "CLIENT_TIMEOUT", message: "Request timed out" });

function timeoutScope(external: AbortSignal | undefined, ms: number) {
  const controller = new AbortController();
  let timedOut = false;
  const timer = setTimeout(() => {
    timedOut = true;
    controller.abort();
  }, ms);
  const forward = () => controller.abort();
  if (external?.aborted) controller.abort();
  else external?.addEventListener("abort", forward, { once: true });
  return {
    signal: controller.signal,
    wasTimeout: () => timedOut,
    dispose() {
      clearTimeout(timer);
      external?.removeEventListener("abort", forward);
    },
  };
}

export interface RequestOptions {
  method?: "GET" | "POST";
  body?: unknown;
  signal?: AbortSignal;
  timeoutMs?: number;
}

export async function request<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const { method = "GET", body, signal, timeoutMs = TIMEOUTS.default } = options;
  const scope = timeoutScope(signal, timeoutMs);
  try {
    let response: Response;
    try {
      response = await fetch(`${API_BASE_URL}${path}`, {
        method,
        headers: {
          Accept: "application/json",
          ...(body !== undefined ? { "Content-Type": "application/json" } : {}),
          ...authHeaders(),
        },
        body: body !== undefined ? JSON.stringify(body) : undefined,
        signal: scope.signal,
      });
    } catch (error) {
      if (error instanceof DOMException && error.name === "AbortError") {
        throw scope.wasTimeout() ? timeoutError() : error;
      }
      throw networkError();
    }

    let text: string;
    try {
      text = await response.text();
    } catch (error) {
      if (error instanceof DOMException && error.name === "AbortError") {
        throw scope.wasTimeout() ? timeoutError() : error;
      }
      throw networkError();
    }

    if (!response.ok) {
      throw reportAuth(
        buildApiError(response.status, text, {
          requestId: response.headers.get("x-request-id"),
          retryAfter: response.headers.get("retry-after"),
        }),
      );
    }
    try {
      return JSON.parse(text) as T;
    } catch {
      throw new ApiError({ status: response.status, code: "INVALID_RESPONSE", message: "Invalid JSON" });
    }
  } finally {
    scope.dispose();
  }
}

export interface UploadOptions {
  signal?: AbortSignal;
  /** Called with 0..1 as bytes are sent. */
  onProgress?: (fraction: number) => void;
  timeoutMs?: number;
}

/** Multipart upload via XMLHttpRequest, because fetch cannot report upload progress. */
export function uploadFile<T>(path: string, file: File, options: UploadOptions = {}): Promise<T> {
  const { signal, onProgress, timeoutMs = TIMEOUTS.upload } = options;
  return new Promise<T>((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open("POST", `${API_BASE_URL}${path}`);
    xhr.responseType = "text";
    xhr.timeout = timeoutMs;
    xhr.setRequestHeader("Accept", "application/json");
    Object.entries(authHeaders()).forEach(([name, value]) => xhr.setRequestHeader(name, value));

    xhr.upload.onprogress = (event) => {
      if (event.lengthComputable && event.total > 0) onProgress?.(event.loaded / event.total);
    };
    xhr.onload = () => {
      if (xhr.status >= 200 && xhr.status < 300) {
        try {
          resolve(JSON.parse(xhr.responseText) as T);
        } catch {
          reject(new ApiError({ status: xhr.status, code: "INVALID_RESPONSE", message: "Invalid JSON" }));
        }
        return;
      }
      reject(
        reportAuth(
          buildApiError(xhr.status, xhr.responseText, {
            requestId: xhr.getResponseHeader("x-request-id"),
            retryAfter: xhr.getResponseHeader("retry-after"),
          }),
        ),
      );
    };
    xhr.onerror = () => reject(networkError());
    xhr.ontimeout = () => reject(timeoutError());
    xhr.onabort = () => reject(new DOMException("Upload cancelled", "AbortError"));

    if (signal?.aborted) {
      reject(new DOMException("Upload cancelled", "AbortError"));
      return;
    }
    signal?.addEventListener("abort", () => xhr.abort(), { once: true });

    const form = new FormData();
    form.append("file", file, file.name);
    xhr.send(form);
  });
}
