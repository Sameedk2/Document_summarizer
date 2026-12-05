import { CaretLeft } from "@phosphor-icons/react";
import { useEffect, useRef, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { PageFade } from "@/components/layout/PageFade";
import { DocumentFacts } from "@/components/summary/DocumentFacts";
import { GeneratingPanel } from "@/components/summary/GeneratingPanel";
import { OptionsForm } from "@/components/summary/OptionsForm";
import { SummaryView } from "@/components/summary/SummaryView";
import { Button, buttonClasses } from "@/components/ui/Button";
import { ErrorPanel } from "@/components/ui/ErrorPanel";
import { Skeleton } from "@/components/ui/Skeleton";
import { useToast } from "@/components/ui/Toast";
import { useDocument, useSummarize, useSummary } from "@/hooks/documents";
import { ApiError, describeError, isNotFound } from "@/lib/api/errors";
import { DEFAULT_OPTIONS, type SummarizationOptions } from "@/lib/api/types";
import { library } from "@/lib/library";

const STACKED_LAYOUT = "(max-width: 1023px)";

function BackLink() {
  return (
    <Link to="/library" className="inline-flex items-center gap-1 rounded-full text-sm font-medium text-muted hover:text-ink">
      <CaretLeft size={16} aria-hidden />
      Library
    </Link>
  );
}

function EmptyResult() {
  return (
    <div className="max-w-[55ch] rounded-surface bg-sheet p-8">
      <h2 className="text-xl font-semibold tracking-tight">No summary yet</h2>
      <p className="mt-2 text-muted">
        Choose the length, style and sections you want, then generate a summary. You will get an
        executive summary, key points, action items, gaps and uncertainties, and page references
        for the claims that matter.
      </p>
    </div>
  );
}

export default function DocumentPage() {
  const { id = "" } = useParams();
  const toast = useToast();
  const resultRef = useRef<HTMLDivElement>(null);

  const documentQuery = useDocument(id);
  const doc = documentQuery.data;
  const summarize = useSummarize(id);
  const summaryQuery = useSummary(id, doc?.status === "completed" || doc?.status === "failed");

  const [options, setOptions] = useState<SummarizationOptions>(DEFAULT_OPTIONS);
  const summary = summarize.data ?? summaryQuery.data ?? null;

  // Show the settings that produced an existing summary, once per summary.
  const syncedStamp = useRef<string | null>(null);
  useEffect(() => {
    const stamp = summary?.metadata.generated_at;
    if (summary && stamp && syncedStamp.current !== stamp) {
      syncedStamp.current = stamp;
      setOptions(summary.options);
    }
  }, [summary]);

  // A document opened by link should still appear in this browser's library.
  useEffect(() => {
    if (doc && !library.getSnapshot().some((entry) => entry.id === doc.document_id)) {
      library.add({
        id: doc.document_id,
        filename: doc.filename,
        fileType: doc.file_type,
        sizeBytes: doc.size_bytes,
        addedAt: doc.created_at,
      });
    }
  }, [doc]);

  useEffect(() => {
    if (doc?.filename) document.title = `${doc.filename} | Marginalia`;
    return () => {
      document.title = "Marginalia";
    };
  }, [doc?.filename]);

  const generating = summarize.isPending || doc?.status === "processing";

  function generate() {
    summarize.mutate(options, {
      onSuccess: () => toast("Summary ready"),
    });
    if (window.matchMedia(STACKED_LAYOUT).matches) {
      const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
      resultRef.current?.scrollIntoView({ behavior: reduce ? "auto" : "smooth", block: "start" });
    }
  }

  if (documentQuery.isPending) {
    return (
      <div className="mx-auto max-w-[1400px] space-y-6 px-4 py-10 sm:px-6 lg:px-10" role="status" aria-label="Loading document">
        <Skeleton className="h-6 w-20" />
        <Skeleton className="h-12 w-1/2" />
        <Skeleton className="h-6 w-2/3" />
        <div className="grid gap-10 pt-6 lg:grid-cols-[19rem_minmax(0,1fr)]">
          <Skeleton className="h-96 w-full rounded-surface" />
          <Skeleton className="h-96 w-full rounded-surface" />
        </div>
      </div>
    );
  }

  if (documentQuery.isError || !doc) {
    const missing = isNotFound(documentQuery.error);
    return (
      <PageFade className="mx-auto max-w-[1400px] space-y-6 px-4 py-10 sm:px-6 lg:px-10">
        <BackLink />
        <div className="max-w-xl">
          <ErrorPanel
            error={describeError(documentQuery.error)}
            onRetry={missing ? undefined : () => void documentQuery.refetch()}
          />
          <div className="mt-4 flex flex-wrap gap-2">
            <Link to="/" className={buttonClasses("primary", "md")}>
              Upload a document
            </Link>
            {missing && library.getSnapshot().some((entry) => entry.id === id) && (
              <Button variant="secondary" onClick={() => library.remove(id)}>
                Remove from library
              </Button>
            )}
          </div>
        </div>
      </PageFade>
    );
  }

  // Prefer the error from this session; otherwise surface why the last run failed.
  const lastError =
    summarize.error ??
    (doc.status === "failed" && doc.last_error_code
      ? new ApiError({ status: 0, code: doc.last_error_code, message: doc.last_error_code })
      : null);

  return (
    <PageFade className="mx-auto max-w-[1400px] px-4 py-8 sm:px-6 lg:px-10 lg:py-12">
      <BackLink />
      <header className="mt-4">
        <h1 className="break-words text-3xl font-semibold tracking-tighter sm:text-4xl">{doc.filename}</h1>
        <DocumentFacts document={doc} />
      </header>

      <div className="mt-10 grid gap-10 lg:grid-cols-[19rem_minmax(0,1fr)] lg:gap-14">
        <OptionsForm value={options} onChange={setOptions} onSubmit={generate} generating={generating} />
        <div ref={resultRef} className="min-w-0 scroll-mt-24">
          {generating ? (
            <GeneratingPanel />
          ) : (
            <div className="space-y-8">
              {lastError && <ErrorPanel error={describeError(lastError)} onRetry={generate} />}
              {summary ? (
                <SummaryView data={summary} filename={doc.filename} />
              ) : (
                !lastError && <EmptyResult />
              )}
            </div>
          )}
        </div>
      </div>
    </PageFade>
  );
}
