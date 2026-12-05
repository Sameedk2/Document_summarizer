import { describe, expect, it } from "vitest";
import type { SummaryResponse } from "@/lib/api/types";
import { markdownFilename, summaryToMarkdown } from "@/lib/summaryMarkdown";

const data: SummaryResponse = {
  document_id: "d",
  options: { length: "medium", style: "professional", include_key_points: true, include_topics: false, include_action_items: true, include_source_references: true },
  summary: {
    title: "Annual report", overview: "Overview.", executive_summary: "Revenue grew.",
    key_points: ["Point A"], topics: ["Topic X"], action_items: ["Do Y"], keywords: ["revenue"],
    caveats: ["Margins unclear"], source_references: [{ page: 3, section: "Highlights", claim: "Revenue grew" }],
  },
  metadata: { model: "grok", strategy: "single_pass", chunk_count: 1, generated_at: "2026-10-03T00:00:00Z", processing_seconds: 1, usage: { prompt_tokens: 1, completion_tokens: 1, total_tokens: 2 }, warnings: [] },
};

describe("summaryToMarkdown", () => {
  const md = summaryToMarkdown(data, "report.pdf");
  it("includes enabled sections with page references", () => {
    expect(md).toContain("# Annual report");
    expect(md).toContain("## Key points");
    expect(md).toContain("- Revenue grew (page 3, Highlights)");
    expect(md).toContain("## Gaps and uncertainties");
  });
  it("omits sections the user turned off", () => {
    expect(md).not.toContain("## Topics");
  });
  it("names the downloaded file after the source", () => {
    expect(markdownFilename("report.final.pdf")).toBe("report.final-summary.md");
  });
});
