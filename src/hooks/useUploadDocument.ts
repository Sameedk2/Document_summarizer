import { useQueryClient } from "@tanstack/react-query";
import { useCallback, useEffect, useRef, useState } from "react";
import { ACCEPTED_EXTENSIONS, MAX_UPLOAD_BYTES } from "@/config";
import { api } from "@/lib/api/documents";
import { ApiError, describeError, type ErrorView } from "@/lib/api/errors";
import type { DocumentMetadata } from "@/lib/api/types";
import { library } from "@/lib/library";
import { keys } from "./documents";

export type UploadState =
  | { phase: "idle" }
  | { phase: "uploading"; file: File; progress: number }
  | { phase: "processing"; file: File }
  | { phase: "error"; file: File | null; error: ErrorView };

/** Same checks the backend makes, run first so obvious mistakes fail instantly. */
function precheck(file: File): ApiError | null {
  const lower = file.name.toLowerCase();
  if (!ACCEPTED_EXTENSIONS.some((ext) => lower.endsWith(ext))) {
    return new ApiError({ status: 0, code: "UNSUPPORTED_FILE_TYPE", message: "Unsupported file type" });
  }
  if (file.size === 0) {
    return new ApiError({ status: 0, code: "EMPTY_FILE", message: "Empty file" });
  }
  if (file.size > MAX_UPLOAD_BYTES) {
    return new ApiError({ status: 0, code: "DOCUMENT_TOO_LARGE", message: "File too large" });
  }
  return null;
}

export function useUploadDocument(onDone: (document: DocumentMetadata) => void) {
  const queryClient = useQueryClient();
  const [state, setState] = useState<UploadState>({ phase: "idle" });
  const controllerRef = useRef<AbortController | null>(null);

  useEffect(() => () => controllerRef.current?.abort(), []);

  const upload = useCallback(
    async (file: File) => {
      const problem = precheck(file);
      if (problem) {
        setState({ phase: "error", file, error: describeError(problem) });
        return;
      }
      controllerRef.current?.abort();
      const controller = new AbortController();
      controllerRef.current = controller;
      setState({ phase: "uploading", file, progress: 0 });

      try {
        const document = await api.uploadDocument(file, {
          signal: controller.signal,
          onProgress: (fraction) =>
            setState(
              fraction >= 1
                ? { phase: "processing", file }
                : { phase: "uploading", file, progress: fraction },
            ),
        });
        queryClient.setQueryData(keys.document(document.document_id), document);
        library.add({
          id: document.document_id,
          filename: document.filename,
          fileType: document.file_type,
          sizeBytes: document.size_bytes,
          addedAt: document.created_at,
        });
        onDone(document);
      } catch (error) {
        if (error instanceof DOMException && error.name === "AbortError") {
          setState({ phase: "idle" });
          return;
        }
        setState({ phase: "error", file, error: describeError(error) });
      }
    },
    [onDone, queryClient],
  );

  const cancel = useCallback(() => {
    controllerRef.current?.abort();
    setState({ phase: "idle" });
  }, []);

  const reset = useCallback(() => setState({ phase: "idle" }), []);

  return { state, upload, cancel, reset };
}
