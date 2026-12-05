import { FileDoc, FileMd, FilePdf, FileTxt, type Icon } from "@phosphor-icons/react";
import type { DocumentType } from "@/lib/api/types";

export const TYPE_LABEL: Record<DocumentType, string> = {
  pdf: "PDF",
  docx: "Word",
  txt: "Text",
  markdown: "Markdown",
};

export const TYPE_ICON: Record<DocumentType, Icon> = {
  pdf: FilePdf,
  docx: FileDoc,
  txt: FileTxt,
  markdown: FileMd,
};
