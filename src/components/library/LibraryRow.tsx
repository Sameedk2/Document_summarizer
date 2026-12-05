import { Trash } from "@phosphor-icons/react";
import { useInView } from "motion/react";
import { useRef } from "react";
import { Link } from "react-router-dom";
import { Skeleton } from "@/components/ui/Skeleton";
import { StatusBadge } from "@/components/ui/StatusBadge";
import { useDocument } from "@/hooks/documents";
import { isNotFound } from "@/lib/api/errors";
import { TYPE_ICON, TYPE_LABEL } from "@/lib/documentTypes";
import { formatBytes, formatDate } from "@/lib/format";
import { library, type LibraryEntry } from "@/lib/library";

/** Live status is fetched only once the row scrolls into view, to stay well inside the API rate limit. */
export function LibraryRow({ entry }: { entry: LibraryEntry }) {
  const ref = useRef<HTMLLIElement>(null);
  const inView = useInView(ref, { once: true });
  const { data, error, isPending } = useDocument(entry.id, { enabled: inView });
  const Icon = TYPE_ICON[entry.fileType];

  return (
    <li ref={ref} className="relative flex items-center gap-4 rounded-control bg-sheet p-4">
      <Icon size={32} className="shrink-0 text-muted" aria-hidden />
      <div className="min-w-0 flex-1">
        <Link
          to={`/documents/${entry.id}`}
          className="block truncate font-medium after:absolute after:inset-0 hover:text-accent"
        >
          {entry.filename}
        </Link>
        <p className="text-sm text-muted">
          {TYPE_LABEL[entry.fileType]}, {formatBytes(entry.sizeBytes)}, added {formatDate(entry.addedAt)}
        </p>
      </div>
      <div className="shrink-0">
        {data ? (
          <StatusBadge status={data.status} />
        ) : error ? (
          <span className="text-sm text-muted">{isNotFound(error) ? "Not on the server" : "Status unknown"}</span>
        ) : isPending && inView ? (
          <Skeleton className="h-7 w-24 rounded-full" />
        ) : null}
      </div>
      <button
        type="button"
        onClick={() => library.remove(entry.id)}
        aria-label={`Remove ${entry.filename} from library`}
        className="relative z-10 grid size-10 shrink-0 place-items-center rounded-full text-muted transition-colors hover:bg-sheet-2 hover:text-danger active:scale-95"
      >
        <Trash size={20} aria-hidden />
      </button>
    </li>
  );
}
