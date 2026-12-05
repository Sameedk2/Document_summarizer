import { Skeleton } from "@/components/ui/Skeleton";
import { useElapsedSeconds } from "@/hooks/useTimers";

/** The backend summarizes in one blocking call, so progress is honest: elapsed time, no fake percentages. */
export function GeneratingPanel() {
  const elapsed = useElapsedSeconds(true);
  return (
    <div>
      <div role="status" aria-live="polite" className="mb-8">
        <h2 className="text-xl font-semibold tracking-tight">Generating your summary</h2>
        <p className="mt-1 max-w-[60ch] text-muted">
          The document is being read and sent to the model. Long documents are split into sections
          first, so they take longer. You can leave this page; the result will be here when you return.
        </p>
        <p className="mt-2 text-sm text-muted">Elapsed: {elapsed} s</p>
      </div>
      <div className="grid gap-10 xl:grid-cols-[minmax(0,1fr)_18rem]" aria-hidden="true">
        <div className="space-y-8">
          <div className="space-y-3">
            <Skeleton className="h-9 w-3/4" />
            <Skeleton className="h-5 w-full" />
            <Skeleton className="h-5 w-5/6" />
          </div>
          <div className="space-y-3">
            <Skeleton className="h-4 w-full" />
            <Skeleton className="h-4 w-full" />
            <Skeleton className="h-4 w-11/12" />
            <Skeleton className="h-4 w-2/3" />
          </div>
          <div className="space-y-3">
            <Skeleton className="h-4 w-5/6" />
            <Skeleton className="h-4 w-4/5" />
            <Skeleton className="h-4 w-3/4" />
          </div>
        </div>
        <div className="hidden space-y-3 xl:block">
          <Skeleton className="h-5 w-24" />
          <Skeleton className="h-20 w-full" />
          <Skeleton className="h-20 w-full" />
        </div>
      </div>
    </div>
  );
}
