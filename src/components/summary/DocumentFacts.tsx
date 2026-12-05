import { StatusBadge } from "@/components/ui/StatusBadge";
import type { DocumentMetadata } from "@/lib/api/types";
import { TYPE_LABEL } from "@/lib/documentTypes";
import { formatBytes, formatDate, formatNumber } from "@/lib/format";

export function DocumentFacts({ document }: { document: DocumentMetadata }) {
  const facts: Array<[string, string]> = [
    ["Type", TYPE_LABEL[document.file_type]],
    ...(document.page_count ? ([["Pages", formatNumber(document.page_count)]] as Array<[string, string]>) : []),
    ["Size", formatBytes(document.size_bytes)],
    ["Characters", formatNumber(document.character_count)],
    ["Uploaded", formatDate(document.created_at)],
  ];
  return (
    <div className="mt-5 flex flex-wrap items-end gap-x-8 gap-y-4">
      <dl className="flex flex-wrap gap-x-8 gap-y-3">
        {facts.map(([label, value]) => (
          <div key={label}>
            <dt className="text-sm text-muted">{label}</dt>
            <dd className="font-medium">{value}</dd>
          </div>
        ))}
      </dl>
      <StatusBadge status={document.status} />
    </div>
  );
}
