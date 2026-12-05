import { WarningCircle } from "@phosphor-icons/react";
import { useCountdown } from "@/hooks/useTimers";
import type { ErrorView } from "@/lib/api/errors";
import { Button } from "./Button";
import { CopyButton } from "./CopyButton";

interface Props {
  error: ErrorView;
  onRetry?: () => void;
  retryLabel?: string;
}

export function ErrorPanel({ error, onRetry, retryLabel = "Try again" }: Props) {
  const wait = useCountdown(error.retryAfterSeconds);
  return (
    <div role="alert" className="rounded-surface border border-danger/50 bg-sheet p-6">
      <div className="flex items-start gap-3">
        <WarningCircle size={24} weight="fill" className="mt-0.5 shrink-0 text-danger" aria-hidden />
        <div className="min-w-0">
          <h2 className="text-lg font-semibold tracking-tight">{error.title}</h2>
          <p className="mt-1 max-w-[60ch] text-muted">{error.hint}</p>
          {error.issues.length > 0 && (
            <ul className="mt-3 list-disc space-y-1 pl-5 text-sm text-muted">
              {error.issues.map((issue) => (
                <li key={`${issue.location}-${issue.message}`}>
                  {issue.location}: {issue.message}
                </li>
              ))}
            </ul>
          )}
          <div className="mt-4 flex flex-wrap items-center gap-3">
            {onRetry && (
              <Button size="sm" onClick={onRetry} disabled={wait > 0}>
                {wait > 0 ? `Try again in ${wait} s` : retryLabel}
              </Button>
            )}
            {error.requestId && (
              <CopyButton
                text={error.requestId}
                label={`Copy request ID`}
                copiedLabel="Request ID copied"
                variant="ghost"
              />
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
