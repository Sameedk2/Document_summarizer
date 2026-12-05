import { Files } from "@phosphor-icons/react";
import { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { PageFade } from "@/components/layout/PageFade";
import { LibraryRow } from "@/components/library/LibraryRow";
import { Button, buttonClasses } from "@/components/ui/Button";
import { useLibrary } from "@/hooks/useLibrary";
import { library } from "@/lib/library";

const CONFIRM_WINDOW_MS = 4_000;

function ClearButton() {
  const [confirming, setConfirming] = useState(false);
  const timer = useRef<ReturnType<typeof setTimeout>>(undefined);
  useEffect(() => () => clearTimeout(timer.current), []);

  function click() {
    if (confirming) {
      library.clear();
      return;
    }
    setConfirming(true);
    timer.current = setTimeout(() => setConfirming(false), CONFIRM_WINDOW_MS);
  }

  return (
    <Button variant={confirming ? "primary" : "ghost"} size="sm" onClick={click}>
      {confirming ? "Confirm clear library" : "Clear library"}
    </Button>
  );
}

export default function LibraryPage() {
  const entries = useLibrary();

  return (
    <PageFade className="mx-auto min-h-[60dvh] max-w-[1400px] px-4 py-10 sm:px-6 lg:px-10 lg:py-14">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-4xl font-semibold tracking-tighter">Library</h1>
          <p className="mt-2 max-w-[60ch] text-muted">
            Documents you uploaded in this browser. The server keeps documents in memory, so they
            disappear from it when the backend restarts.
          </p>
        </div>
        {entries.length > 0 && <ClearButton />}
      </div>

      {entries.length === 0 ? (
        <div className="mt-12 flex max-w-md flex-col items-start gap-4 rounded-surface bg-sheet p-8">
          <Files size={40} className="text-muted" aria-hidden />
          <h2 className="text-xl font-semibold tracking-tight">Nothing here yet</h2>
          <p className="text-muted">Upload a document and it will be listed here, with its status.</p>
          <Link to="/" className={buttonClasses("primary", "md")}>
            Upload a document
          </Link>
        </div>
      ) : (
        <ul className="mt-10 grid gap-2">
          {entries.map((entry) => (
            <LibraryRow key={entry.id} entry={entry} />
          ))}
        </ul>
      )}
    </PageFade>
  );
}
