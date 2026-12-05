import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { onAuthRequired, setToken } from "@/lib/auth";
import { api } from "@/lib/api/documents";
import { ApiError, describeError } from "@/lib/api/errors";

function jsonResponse(body: unknown, init: ResponseInit = {}) {
  return new Response(JSON.stringify(body), {
    headers: { "Content-Type": "application/json", ...(init.headers ?? {}) },
    ...init,
  });
}

const envelope = (code: string, message = "msg") => ({ error: { code, message, request_id: "req-123" } });

describe("api client", () => {
  const fetchMock = vi.fn();
  beforeEach(() => {
    vi.stubGlobal("fetch", fetchMock);
    setToken(null);
  });
  afterEach(() => {
    fetchMock.mockReset();
    vi.unstubAllGlobals();
  });

  it("returns parsed JSON and calls the real endpoint", async () => {
    fetchMock.mockResolvedValue(jsonResponse({ status: "healthy", version: "1.0.0" }));
    await expect(api.health()).resolves.toEqual({ status: "healthy", version: "1.0.0" });
    expect(fetchMock.mock.calls[0][0]).toBe("/health");
  });

  it("posts summarization options as JSON to the summarize endpoint", async () => {
    fetchMock.mockResolvedValue(jsonResponse({}));
    const options = {
      length: "short", style: "executive", include_key_points: true,
      include_topics: false, include_action_items: true, include_source_references: true,
    } as const;
    await api.summarize("3f2b8c1e-5a7d-4e0b-9c63-1d2f4a8b9e10", options);
    const [url, init] = fetchMock.mock.calls[0];
    expect(url).toBe("/api/v1/documents/3f2b8c1e-5a7d-4e0b-9c63-1d2f4a8b9e10/summarize");
    expect(init.method).toBe("POST");
    expect(JSON.parse(init.body)).toEqual(options);
  });

  it("maps the backend error envelope, request ID and Retry-After", async () => {
    fetchMock.mockResolvedValue(
      jsonResponse(envelope("RATE_LIMIT_EXCEEDED"), { status: 429, headers: { "Retry-After": "12" } }),
    );
    const error = await api.getDocument("x").catch((e) => e);
    expect(error).toBeInstanceOf(ApiError);
    expect(error).toMatchObject({ status: 429, code: "RATE_LIMIT_EXCEEDED", requestId: "req-123", retryAfterSeconds: 12 });
  });

  it("keeps validation details without inventing any", async () => {
    fetchMock.mockResolvedValue(
      jsonResponse(
        { error: { code: "VALIDATION_ERROR", message: "bad", details: [{ location: "body.length", message: "Input should be 'short'" }] } },
        { status: 422 },
      ),
    );
    const error = (await api.summarize("x", {} as never).catch((e) => e)) as ApiError;
    expect(error.details).toEqual([{ location: "body.length", message: "Input should be 'short'" }]);
  });

  it("treats a non-envelope 5xx (e.g. proxy failure) as an unreachable service", async () => {
    fetchMock.mockResolvedValue(new Response("", { status: 502 }));
    const error = (await api.health().catch((e) => e)) as ApiError;
    expect(error.code).toBe("SERVICE_UNREACHABLE");
  });

  it("converts network failures to NETWORK_ERROR", async () => {
    fetchMock.mockRejectedValue(new TypeError("Failed to fetch"));
    const error = (await api.health().catch((e) => e)) as ApiError;
    expect(error.code).toBe("NETWORK_ERROR");
  });

  it("rejects invalid JSON from a success response", async () => {
    fetchMock.mockResolvedValue(new Response("<html>", { status: 200 }));
    const error = (await api.health().catch((e) => e)) as ApiError;
    expect(error.code).toBe("INVALID_RESPONSE");
  });

  it("attaches the bearer token and asks for access on 401", async () => {
    setToken("secret-token");
    const listener = vi.fn();
    const off = onAuthRequired(listener);
    fetchMock.mockResolvedValue(new Response("", { status: 401 }));
    const error = (await api.health().catch((e) => e)) as ApiError;
    expect(fetchMock.mock.calls[0][1].headers.Authorization).toBe("Bearer secret-token");
    expect(error.code).toBe("UNAUTHORIZED");
    expect(listener).toHaveBeenCalledTimes(1);
    off();
  });

  it("sends no Authorization header when no token is set", async () => {
    fetchMock.mockResolvedValue(jsonResponse({ status: "healthy", version: "1" }));
    await api.health();
    expect(fetchMock.mock.calls[0][1].headers.Authorization).toBeUndefined();
  });
});

describe("describeError", () => {
  it("has specific copy for every backend error code", () => {
    const codes = [
      "UNSUPPORTED_FILE_TYPE", "MIME_TYPE_MISMATCH", "DOCUMENT_TOO_LARGE", "EMPTY_FILE",
      "INVALID_FILE_CONTENT", "CORRUPT_DOCUMENT", "DOCUMENT_ENCRYPTED", "TEXT_EXTRACTION_FAILED",
      "EMPTY_DOCUMENT", "DOCUMENT_TOO_LONG", "INVALID_DOCUMENT_ID", "DOCUMENT_NOT_FOUND",
      "SUMMARY_NOT_FOUND", "PROCESSING_IN_PROGRESS", "VALIDATION_ERROR", "RATE_LIMIT_EXCEEDED",
      "CONFIGURATION_ERROR", "AI_PROVIDER_ERROR", "AI_TIMEOUT", "AI_RATE_LIMITED",
      "AI_RESPONSE_INVALID", "INTERNAL_ERROR",
    ];
    for (const code of codes) {
      const view = describeError(new ApiError({ status: 400, code, message: "x" }));
      expect(view.title, code).not.toBe("Something went wrong");
    }
  });

  it("falls back safely for unknown errors", () => {
    expect(describeError(new Error("boom")).title).toBe("Something went wrong");
  });
});
