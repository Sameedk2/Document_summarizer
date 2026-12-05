import { CaretDown, DownloadSimple, Info, Warning } from "@phosphor-icons/react";
import { motion, type Variants } from "motion/react";
import { Button } from "@/components/ui/Button";
import { CopyButton } from "@/components/ui/CopyButton";
import type { SummaryResponse } from "@/lib/api/types";
import { formatDate, formatNumber, formatSeconds, plural } from "@/lib/format";
import { markdownFilename, summaryToMarkdown } from "@/lib/summaryMarkdown";

// The one orchestrated motion moment in the app: a finished summary settles into place.
const container: Variants = { hidden: {}, show: { transition: { staggerChildren: 0.07 } } };
const item: Variants = {
  hidden: { opacity: 0, y: 10 },
  show: { opacity: 1, y: 0, transition: { duration: 0.45, ease: [0.16, 1, 0.3, 1] } },
};

function Heading({ children }: { children: string }) {
  return <h3 className="mb-3 text-lg font-semibold tracking-tight">{children}</h3>;
}

function download(text: string, filename: string) {
  const url = URL.createObjectURL(new Blob([text], { type: "text/markdown;charset=utf-8" }));
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  link.click();
  URL.revokeObjectURL(url);
}

export function SummaryView({ data, filename }: { data: SummaryResponse; filename: string }) {
  const { summary, options, metadata } = data;
  const markdown = () => summaryToMarkdown(data, filename);
  const showSources = options.include_source_references;
  const paragraphs = summary.executive_summary.split(/\n{2,}/).filter(Boolean);

  return (
    <motion.article
      variants={container}
      initial="hidden"
      animate="show"
      aria-label="Summary"
      className="grid gap-12 xl:grid-cols-[minmax(0,1fr)_18rem]"
    >
      <div className="min-w-0 space-y-10">
        <motion.header variants={item}>
          <h2 className="max-w-[28ch] text-3xl font-semibold leading-tight tracking-tight sm:text-4xl">
            {summary.title}
          </h2>
          <p className="mt-4 max-w-[62ch] text-lg leading-8 text-muted">{summary.overview}</p>
          <div className="mt-5 flex flex-wrap gap-2">
            <CopyButton text={markdown} label="Copy as Markdown" copiedLabel="Summary copied" />
            <Button
              size="sm"
              variant="secondary"
              icon={<DownloadSimple size={16} aria-hidden />}
              onClick={() => download(markdown(), markdownFilename(filename))}
            >
              Download Markdown
            </Button>
          </div>
        </motion.header>

        {metadata.warnings.length > 0 && (
          <motion.div variants={item} role="status" className="flex gap-3 rounded-control bg-accent-soft p-4 text-sm">
            <Info size={20} className="mt-0.5 shrink-0 text-accent" aria-hidden />
            <ul className="space-y-1">
              {metadata.warnings.map((warning) => (
                <li key={warning}>{warning}</li>
              ))}
            </ul>
          </motion.div>
        )}

        <motion.section variants={item} aria-labelledby="exec-title">
          <h3 id="exec-title" className="mb-3 text-lg font-semibold tracking-tight">
            Summary
          </h3>
          <div className="max-w-[65ch] space-y-4 text-[1.0625rem] leading-8">
            {paragraphs.map((paragraph) => (
              <p key={paragraph}>{paragraph}</p>
            ))}
          </div>
        </motion.section>

        {options.include_key_points && summary.key_points.length > 0 && (
          <motion.section variants={item}>
            <Heading>Key points</Heading>
            <ul className="max-w-[65ch] list-disc space-y-3 pl-5 leading-7 marker:text-accent">
              {summary.key_points.map((point) => (
                <li key={point}>{point}</li>
              ))}
            </ul>
          </motion.section>
        )}

        {options.include_action_items && (
          <motion.section variants={item}>
            <Heading>Action items</Heading>
            {summary.action_items.length > 0 ? (
              <ul className="max-w-[65ch] list-disc space-y-3 pl-5 leading-7 marker:text-accent">
                {summary.action_items.map((entry) => (
                  <li key={entry}>{entry}</li>
                ))}
              </ul>
            ) : (
              <p className="text-muted">The document does not state any action items.</p>
            )}
          </motion.section>
        )}

        {((options.include_topics && summary.topics.length > 0) || summary.keywords.length > 0) && (
          <motion.section variants={item} className="space-y-6">
            {options.include_topics && summary.topics.length > 0 && (
              <div>
                <Heading>Topics</Heading>
                <ul className="flex flex-wrap gap-2">
                  {summary.topics.map((topic) => (
                    <li key={topic} className="rounded-full bg-sheet px-4 py-1.5 text-sm font-medium">
                      {topic}
                    </li>
                  ))}
                </ul>
              </div>
            )}
            {summary.keywords.length > 0 && (
              <p className="max-w-[65ch] text-sm text-muted">
                <span className="font-medium text-ink">Keywords: </span>
                {summary.keywords.join(", ")}
              </p>
            )}
          </motion.section>
        )}

        {summary.caveats.length > 0 && (
          <motion.section variants={item} className="rounded-surface bg-sheet p-5">
            <h3 className="mb-3 flex items-center gap-2 text-lg font-semibold tracking-tight">
              <Warning size={22} className="text-accent" aria-hidden />
              Gaps and uncertainties
            </h3>
            <ul className="max-w-[65ch] list-disc space-y-2 pl-5 leading-7 marker:text-muted">
              {summary.caveats.map((caveat) => (
                <li key={caveat}>{caveat}</li>
              ))}
            </ul>
          </motion.section>
        )}

        <motion.details variants={item} className="group rounded-control bg-sheet px-4 py-3">
          <summary className="flex cursor-pointer list-none items-center justify-between gap-3 text-sm font-medium [&::-webkit-details-marker]:hidden">
            How this summary was generated
            <CaretDown size={16} className="transition-transform group-open:rotate-180" aria-hidden />
          </summary>
          <dl className="mt-4 grid gap-x-8 gap-y-3 text-sm sm:grid-cols-2">
            {(
              [
                ["Model", metadata.model],
                ["Method", metadata.strategy === "map_reduce" ? `Split into ${plural(metadata.chunk_count, "section")}, then combined` : "Single pass"],
                ["Time taken", formatSeconds(metadata.processing_seconds)],
                ["Tokens used", formatNumber(metadata.usage.total_tokens)],
                ["Generated", formatDate(metadata.generated_at)],
              ] as Array<[string, string]>
            ).map(([label, value]) => (
              <div key={label}>
                <dt className="text-muted">{label}</dt>
                <dd className="font-medium">{value}</dd>
              </div>
            ))}
          </dl>
        </motion.details>
      </div>

      {showSources && (
        <motion.aside variants={item} aria-labelledby="sources-title" className="xl:sticky xl:top-24 xl:self-start">
          <h3 id="sources-title" className="mb-3 text-lg font-semibold tracking-tight">
            Sources
          </h3>
          {summary.source_references.length === 0 ? (
            <p className="text-sm text-muted">The model did not return any page references for this summary.</p>
          ) : (
            <ul className="max-h-[calc(100dvh-10rem)] space-y-3 overflow-y-auto pr-1">
              {summary.source_references.map((ref, index) => (
                <li key={`${index}-${ref.claim}`} className="rounded-control bg-sheet p-4 text-sm">
                  {(ref.page || ref.section) && (
                    <p className="mb-2 flex flex-wrap items-center gap-2">
                      {ref.page && (
                        <span className="rounded-full bg-accent px-2.5 py-0.5 text-xs font-semibold text-accent-ink">
                          Page {ref.page}
                        </span>
                      )}
                      {ref.section && <span className="font-medium">{ref.section}</span>}
                    </p>
                  )}
                  <p className="leading-6 text-muted">{ref.claim}</p>
                </li>
              ))}
            </ul>
          )}
        </motion.aside>
      )}
    </motion.article>
  );
}
