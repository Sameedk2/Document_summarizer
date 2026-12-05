import { Flag, ListChecks, Quotes, TextAlignLeft, Warning, FileMd } from "@phosphor-icons/react";
import type { Icon } from "@phosphor-icons/react";
import { Link } from "react-router-dom";
import { LibraryRow } from "@/components/library/LibraryRow";
import { PageFade } from "@/components/layout/PageFade";
import { UploadPanel } from "@/components/upload/UploadPanel";
import { useLibrary } from "@/hooks/useLibrary";

const OUTPUT: Array<{ icon: Icon; title: string; text: string }> = [
  { icon: TextAlignLeft, title: "Executive summary", text: "The main message, in the length and style you choose." },
  { icon: ListChecks, title: "Key points and action items", text: "Scannable lists, limited to what the document actually states." },
  { icon: Quotes, title: "Source references", text: "Page numbers and sections beside the claims they support." },
  { icon: Warning, title: "Gaps and uncertainties", text: "Where the document is unclear, incomplete or contradicts itself." },
  { icon: Flag, title: "Topics and keywords", text: "A quick map of what the document covers." },
  { icon: FileMd, title: "Markdown export", text: "Copy the finished summary or download it as a file." },
];

export default function HomePage() {
  const recent = useLibrary().slice(0, 4);

  return (
    <PageFade>
      <section className="mx-auto grid min-h-[calc(100dvh-4rem)] max-w-[1400px] items-center gap-10 px-4 pb-16 pt-12 sm:px-6 lg:grid-cols-12 lg:gap-14 lg:px-10 lg:pt-20">
        <div className="lg:col-span-5">
          <h1 className="text-4xl font-semibold leading-[1.05] tracking-tighter sm:text-5xl lg:text-6xl">
            Summaries that cite their pages.
          </h1>
          <p className="mt-6 max-w-[34ch] text-lg leading-8 text-muted">
            Upload a PDF, Word, text or Markdown file. Get a structured summary with page references you can check.
          </p>
        </div>
        <div className="lg:col-span-7">
          <UploadPanel />
        </div>
      </section>

      {recent.length > 0 && (
        <section aria-labelledby="recent-title" className="mx-auto max-w-[1400px] px-4 pb-20 sm:px-6 lg:px-10">
          <div className="mb-5 flex items-baseline justify-between gap-4">
            <h2 id="recent-title" className="text-2xl font-semibold tracking-tight">
              Recent documents
            </h2>
            <Link to="/library" className="text-sm font-medium text-accent hover:underline">
              View library
            </Link>
          </div>
          <ul className="grid gap-2 lg:grid-cols-2">
            {recent.map((entry) => (
              <LibraryRow key={entry.id} entry={entry} />
            ))}
          </ul>
        </section>
      )}

      <section aria-labelledby="output-title" className="mx-auto max-w-[1400px] px-4 pb-24 sm:px-6 lg:px-10">
        <h2 id="output-title" className="max-w-[20ch] text-3xl font-semibold leading-tight tracking-tight sm:text-4xl">
          A summary built to be checked.
        </h2>
        <dl className="mt-10 grid gap-x-16 gap-y-8 md:grid-cols-2">
          {OUTPUT.map(({ icon: Icon, title, text }) => (
            <div key={title} className="flex gap-4">
              <Icon size={28} className="mt-0.5 shrink-0 text-accent" aria-hidden />
              <div>
                <dt className="font-semibold">{title}</dt>
                <dd className="mt-1 max-w-[45ch] text-muted">{text}</dd>
              </div>
            </div>
          ))}
        </dl>
      </section>
    </PageFade>
  );
}
