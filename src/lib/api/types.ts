/** Mirrors the backend's Pydantic schemas (backend/app/models/schemas.py). */
export type DocumentType = "pdf" | "docx" | "txt" | "markdown";
export type ProcessingStatus = "uploaded" | "processing" | "completed" | "failed";
export type SummaryLength = "short" | "medium" | "detailed";
export type SummaryStyle = "professional" | "simple" | "technical" | "executive";
export type SummaryStrategy = "single_pass" | "map_reduce";

export interface DocumentMetadata {
  document_id: string;
  filename: string;
  file_type: DocumentType;
  size_bytes: number;
  page_count: number | null;
  character_count: number;
  status: ProcessingStatus;
  created_at: string;
  last_error_code: string | null;
}

export interface SummarizationOptions {
  length: SummaryLength;
  style: SummaryStyle;
  include_key_points: boolean;
  include_topics: boolean;
  include_action_items: boolean;
  include_source_references: boolean;
}

export interface SourceReference {
  page: number | null;
  section: string | null;
  claim: string;
}

export interface StructuredSummary {
  title: string;
  overview: string;
  executive_summary: string;
  key_points: string[];
  topics: string[];
  action_items: string[];
  keywords: string[];
  caveats: string[];
  source_references: SourceReference[];
}

export interface TokenUsage {
  prompt_tokens: number;
  completion_tokens: number;
  total_tokens: number;
}

export interface SummaryMetadata {
  model: string;
  strategy: SummaryStrategy;
  chunk_count: number;
  generated_at: string;
  processing_seconds: number;
  usage: TokenUsage;
  warnings: string[];
}

export interface SummaryResponse {
  document_id: string;
  options: SummarizationOptions;
  summary: StructuredSummary;
  metadata: SummaryMetadata;
}

export interface HealthResponse {
  status: string;
  version: string;
}

export const DEFAULT_OPTIONS: SummarizationOptions = {
  length: "medium",
  style: "professional",
  include_key_points: true,
  include_topics: true,
  include_action_items: true,
  include_source_references: true,
};
