import { CheckCircle, CircleNotch, FileText, WarningCircle } from "@phosphor-icons/react";
import type { ReactNode } from "react";
import type { ProcessingStatus } from "@/lib/api/types";
import { cn } from "@/lib/utils";

const CONFIG: Record<ProcessingStatus, { label: string; icon: ReactNode; className: string }> = {
  uploaded: { label: "Ready", icon: <FileText size={16} aria-hidden />, className: "text-muted" },
  processing: {
    label: "Summarizing",
    icon: <CircleNotch size={16} className="motion-safe:animate-spin" aria-hidden />,
    className: "text-accent",
  },
  completed: { label: "Summarized", icon: <CheckCircle size={16} weight="fill" aria-hidden />, className: "text-accent" },
  failed: { label: "Failed", icon: <WarningCircle size={16} weight="fill" aria-hidden />, className: "text-danger" },
};

export function StatusBadge({ status }: { status: ProcessingStatus }) {
  const { label, icon, className } = CONFIG[status];
  return (
    <span className={cn("inline-flex items-center gap-1.5 rounded-full bg-sheet-2 px-3 py-1 text-sm font-medium", className)}>
      {icon}
      {label}
    </span>
  );
}
