import { FileArrowUp, WarningCircle } from "@phosphor-icons/react";
import { motion } from "motion/react";
import { useCallback, useEffect, useRef, useState, type ChangeEvent, type DragEvent } from "react";
import { useNavigate } from "react-router-dom";
import { Button } from "@/components/ui/Button";
import { ACCEPT_ATTRIBUTE, MAX_UPLOAD_MB } from "@/config";
import { useUploadDocument } from "@/hooks/useUploadDocument";
import type { DocumentMetadata } from "@/lib/api/types";
import { formatBytes } from "@/lib/format";
import { cn } from "@/lib/utils";

const hasFiles = (event: DragEvent) => Array.from(event.dataTransfer.types).includes("Files");

export function UploadPanel() {
  const navigate = useNavigate();
  const onDone = useCallback(
    (document: DocumentMetadata) => navigate(`/documents/${document.document_id}`),
    [navigate],
  );
  const { state, upload, cancel, reset } = useUploadDocument(onDone);
  const [dragging, setDragging] = useState(false);
  const dragDepth = useRef(0);
  const inputRef = useRef<HTMLInputElement>(null);
  const busy = state.phase === "uploading" || state.phase === "processing";

  // Dropping a file outside the drop area would make the browser navigate to it.
  useEffect(() => {
    const ignore = (event: Event) => event.preventDefault();
    window.addEventListener("dragover", ignore);
    window.addEventListener("drop", ignore);
    return () => {
      window.removeEventListener("dragover", ignore);
      window.removeEventListener("drop", ignore);
    };
  }, []);

  function onPick(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    event.target.value = ""; // allow choosing the same file again
    if (file) void upload(file);
  }

  function onDrop(event: DragEvent) {
    event.preventDefault();
    dragDepth.current = 0;
    setDragging(false);
    const file = event.dataTransfer.files?.[0];
    if (file && !busy) void upload(file);
  }

  return (
    <section aria-labelledby="upload-title" className="rounded-surface bg-sheet p-4 sm:p-6">
      <h2 id="upload-title" className="sr-only">
        Upload a document
      </h2>
      <motion.div
        animate={{ scale: dragging ? 1.012 : 1 }}
        transition={{ type: "spring", stiffness: 300, damping: 24 }}
        onDragEnter={(event) => {
          if (!hasFiles(event) || busy) return;
          dragDepth.current += 1;
          setDragging(true);
        }}
        onDragLeave={() => {
          dragDepth.current = Math.max(0, dragDepth.current - 1);
          if (dragDepth.current === 0) setDragging(false);
        }}
        onDragOver={(event) => event.preventDefault()}
        onDrop={onDrop}
        className={cn(
          "flex min-h-[22rem] flex-col items-center justify-center rounded-control border-2 border-dashed px-6 py-10 text-center transition-colors",
          dragging ? "border-accent bg-accent-soft" : "border-line",
        )}
      >
        <input
          ref={inputRef}
          type="file"
          accept={ACCEPT_ATTRIBUTE}
          onChange={onPick}
          className="sr-only"
          tabIndex={-1}
          aria-hidden
        />

        {busy ? (
          <div className="w-full max-w-sm" role="status" aria-live="polite">
            <p className="truncate font-medium">{state.file.name}</p>
            <p className="mt-0.5 text-sm text-muted">{formatBytes(state.file.size)}</p>
            <div className="mt-5 h-1.5 w-full overflow-hidden rounded-full bg-sheet-2">
              <motion.div
                className={cn("h-full origin-left rounded-full bg-accent", state.phase === "processing" && "motion-safe:animate-pulse")}
                initial={false}
                animate={{ scaleX: state.phase === "uploading" ? state.progress : 1 }}
                transition={{ ease: "easeOut", duration: 0.2 }}
              />
            </div>
            <p className="mt-3 text-sm text-muted">
              {state.phase === "uploading"
                ? `Uploading, ${Math.round(state.progress * 100)}%`
                : "Reading the document and extracting its text"}
            </p>
            {state.phase === "uploading" && (
              <Button variant="ghost" size="sm" className="mt-4" onClick={cancel}>
                Cancel upload
              </Button>
            )}
          </div>
        ) : (
          <>
            <FileArrowUp size={44} className={dragging ? "text-accent" : "text-muted"} aria-hidden />
            {state.phase === "error" && (
              <div role="alert" className="mt-5 max-w-sm rounded-control bg-paper p-4 text-left">
                <p className="flex items-start gap-2 font-medium text-danger">
                  <WarningCircle size={20} weight="fill" className="mt-0.5 shrink-0" aria-hidden />
                  {state.error.title}
                </p>
                <p className="mt-1 text-sm text-muted">{state.error.hint}</p>
                {state.error.requestId && (
                  <p className="mt-2 break-all text-xs text-muted">Request ID: {state.error.requestId}</p>
                )}
              </div>
            )}
            <p className="mt-5 text-lg font-medium tracking-tight">
              {dragging ? "Release to upload" : "Drop a file here"}
            </p>
            <p className="mt-1 max-w-xs text-sm text-muted">
              PDF, DOCX, TXT or Markdown, up to {MAX_UPLOAD_MB} MB.
            </p>
            <Button
              className="mt-6"
              onClick={() => {
                if (state.phase === "error") reset();
                inputRef.current?.click();
              }}
            >
              Choose a file
            </Button>
          </>
        )}
      </motion.div>
      <p className="mt-4 px-1 text-sm text-muted">
        The text of your document is sent to xAI to generate the summary.
      </p>
    </section>
  );
}
