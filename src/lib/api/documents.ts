import { TIMEOUTS } from "@/config";
import { request, uploadFile, type UploadOptions } from "./client";
import type {
  DocumentMetadata,
  HealthResponse,
  SummarizationOptions,
  SummaryResponse,
} from "./types";

const documentPath = (id: string) => `/api/v1/documents/${encodeURIComponent(id)}`;

/** The single place that knows the backend's endpoints. Everything else imports `api`. */
export const api = {
  health: (signal?: AbortSignal) => request<HealthResponse>("/health", { signal }),

  uploadDocument: (file: File, options?: UploadOptions) =>
    uploadFile<DocumentMetadata>("/api/v1/documents/upload", file, options),

  getDocument: (id: string, signal?: AbortSignal) =>
    request<DocumentMetadata>(documentPath(id), { signal }),

  summarize: (id: string, options: SummarizationOptions, signal?: AbortSignal) =>
    request<SummaryResponse>(`${documentPath(id)}/summarize`, {
      method: "POST",
      body: options,
      signal,
      timeoutMs: TIMEOUTS.summarize,
    }),

  getSummary: (id: string, signal?: AbortSignal) =>
    request<SummaryResponse>(`${documentPath(id)}/summary`, { signal }),
};
