"""Summarisation orchestration: single-pass or map-reduce, with validation and retries."""

import contextvars
import logging
from collections.abc import Callable, Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from typing import TypeVar

from pydantic import BaseModel, ValidationError

from app.core.config import Settings
from app.core.errors import MalformedAIResponseError
from app.models.domain import ExtractedDocument, TextChunk
from app.models.schemas import (
    ChunkNotes,
    SourceReference,
    StructuredSummary,
    SummarizationOptions,
    SummaryStrategy,
    TokenUsage,
)
from app.prompts.summarization import (
    SYSTEM_PROMPT,
    build_chunk_notes_prompt,
    build_consolidation_prompt,
    build_repair_suffix,
    build_reduce_prompt,
    build_summary_prompt,
)
from app.services.chunking_service import ChunkingService
from app.services.llm_provider import LLMProvider
from app.utils.text_processing import extract_json_object, render_pages

logger = logging.getLogger(__name__)

T = TypeVar("T")
M = TypeVar("M", bound=BaseModel)

_MAX_ERROR_SUMMARY_ITEMS = 5


@dataclass(frozen=True, slots=True)
class SummarizationResult:
    summary: StructuredSummary
    strategy: SummaryStrategy
    chunk_count: int
    usage: TokenUsage
    warnings: list[str]


class SummarizationService:
    """Document in, validated ``StructuredSummary`` out.

    Strategy selection lives in ``summarize`` so alternatives (hierarchical,
    refine, retrieval-based) can be added without touching callers.
    """

    def __init__(self, llm: LLMProvider, chunker: ChunkingService, settings: Settings) -> None:
        self._llm = llm
        self._chunker = chunker
        self._single_pass_max_chars = settings.single_pass_max_chars
        self._concurrency = settings.map_concurrency
        self._max_reduce_chars = settings.max_reduce_input_chars
        self._max_rounds = settings.max_consolidation_rounds
        self._max_attempts = 1 + settings.llm_validation_retries

    @property
    def model_name(self) -> str:
        return self._llm.model_name

    def summarize(
        self, document: ExtractedDocument, options: SummarizationOptions
    ) -> SummarizationResult:
        warnings: list[str] = []
        if document.character_count <= self._single_pass_max_chars:
            strategy, chunk_count = SummaryStrategy.SINGLE_PASS, 1
            summary, usage = self._single_pass(document, options)
        else:
            chunks = self._chunker.chunk(document)
            strategy, chunk_count = SummaryStrategy.MAP_REDUCE, len(chunks)
            summary, usage = self._map_reduce(chunks, options, warnings)

        logger.info(
            "summarization_completed",
            extra={"strategy": strategy.value, "chunk_count": chunk_count,
                   "total_tokens": usage.total_tokens},
        )
        summary = self._apply_options(summary, options)
        summary = self._sanitize_references(summary, document, warnings)
        return SummarizationResult(summary, strategy, chunk_count, usage, warnings)

    # --- strategies ----------------------------------------------------------------
    def _single_pass(
        self, document: ExtractedDocument, options: SummarizationOptions
    ) -> tuple[StructuredSummary, TokenUsage]:
        prompt = build_summary_prompt(render_pages(document.pages), options)
        return self._generate_validated(prompt, StructuredSummary)

    def _map_reduce(
        self,
        chunks: Sequence[TextChunk],
        options: SummarizationOptions,
        warnings: list[str],
    ) -> tuple[StructuredSummary, TokenUsage]:
        logger.info("map_phase_started", extra={"chunk_count": len(chunks)})
        mapped = self._run_parallel(
            lambda chunk: self._notes_for_chunk(chunk, len(chunks)), list(chunks)
        )
        notes = [note for note, _ in mapped]
        usage = self._sum_usage(u for _, u in mapped)

        notes, consolidation_usage = self._fit_notes(notes, warnings)
        usage += consolidation_usage

        logger.info("reduce_phase_started", extra={"note_count": len(notes)})
        summary, final_usage = self._generate_validated(
            build_reduce_prompt(notes, options), StructuredSummary
        )
        return summary, usage + final_usage

    def _notes_for_chunk(self, chunk: TextChunk, total: int) -> tuple[ChunkNotes, TokenUsage]:
        prompt = build_chunk_notes_prompt(chunk.text, chunk.index, total)
        return self._generate_validated(prompt, ChunkNotes)

    # --- notes consolidation (keeps the reduce prompt inside the size budget) -----------
    def _fit_notes(
        self, notes: list[ChunkNotes], warnings: list[str]
    ) -> tuple[list[ChunkNotes], TokenUsage]:
        usage = TokenUsage()
        for _ in range(self._max_rounds):
            if self._notes_size(notes) <= self._max_reduce_chars:
                return notes, usage
            groups = self._group_notes(notes)
            if all(len(group) == 1 for group in groups):
                break  # nothing can be merged any further
            logger.info("consolidation_round", extra={"group_count": len(groups)})
            merged = self._run_parallel(self._consolidate_group, groups)
            notes = [note for note, _ in merged]
            usage += self._sum_usage(u for _, u in merged)
        if self._notes_size(notes) > self._max_reduce_chars:
            warnings.append(
                "Intermediate notes exceeded the configured size limit; "
                "the summary may omit minor details."
            )
        return notes, usage

    def _consolidate_group(self, group: list[ChunkNotes]) -> tuple[ChunkNotes, TokenUsage]:
        if len(group) == 1:
            return group[0], TokenUsage()
        return self._generate_validated(build_consolidation_prompt(group), ChunkNotes)

    def _group_notes(self, notes: list[ChunkNotes]) -> list[list[ChunkNotes]]:
        groups: list[list[ChunkNotes]] = []
        current: list[ChunkNotes] = []
        size = 0
        for note in notes:
            note_size = len(note.model_dump_json())
            if current and size + note_size > self._max_reduce_chars:
                groups.append(current)
                current, size = [], 0
            current.append(note)
            size += note_size
        if current:
            groups.append(current)
        return groups

    @staticmethod
    def _notes_size(notes: Sequence[ChunkNotes]) -> int:
        return sum(len(note.model_dump_json()) for note in notes)

    # --- LLM call with structured-output validation -------------------------------------
    def _generate_validated(self, user_prompt: str, model_cls: type[M]) -> tuple[M, TokenUsage]:
        """Call the LLM and validate the output, re-prompting on malformed output."""
        usage = TokenUsage()
        prompt = user_prompt
        for attempt in range(1, self._max_attempts + 1):
            result = self._llm.summarize(SYSTEM_PROMPT, prompt)
            usage += result.usage
            try:
                return model_cls.model_validate(extract_json_object(result.text)), usage
            except ValueError as exc:  # includes pydantic.ValidationError
                reason = self._describe_error(exc)
                logger.warning(
                    "ai_output_invalid",
                    extra={"attempt": attempt, "schema": model_cls.__name__, "reason": reason},
                )
                prompt = user_prompt + build_repair_suffix(reason)
        raise MalformedAIResponseError()

    @staticmethod
    def _describe_error(exc: ValueError) -> str:
        """Short, value-free error description (safe to log and to send to the model)."""
        if isinstance(exc, ValidationError):
            issues = [
                f"{'.'.join(str(p) for p in err['loc'])}: {err['msg']}"
                for err in exc.errors()[:_MAX_ERROR_SUMMARY_ITEMS]
            ]
            return "; ".join(issues)
        return str(exc)[:200]

    # --- post-processing safeguards ---------------------------------------------------------
    @staticmethod
    def _apply_options(
        summary: StructuredSummary, options: SummarizationOptions
    ) -> StructuredSummary:
        """Enforce options in code; the model may ignore prompt instructions."""
        updates: dict[str, list] = {}
        if not options.include_key_points:
            updates["key_points"] = []
        if not options.include_topics:
            updates["topics"] = []
        if not options.include_action_items:
            updates["action_items"] = []
        if not options.include_source_references:
            updates["source_references"] = []
        return summary.model_copy(update=updates)

    @staticmethod
    def _sanitize_references(
        summary: StructuredSummary, document: ExtractedDocument, warnings: list[str]
    ) -> StructuredSummary:
        """Drop cited page numbers that do not exist in the source document."""
        valid_pages = document.page_numbers
        cleaned: list[SourceReference] = []
        invalid = 0
        for ref in summary.source_references:
            if ref.page is not None and ref.page not in valid_pages:
                invalid += 1
                ref = ref.model_copy(update={"page": None})
            cleaned.append(ref)
        if invalid:
            warnings.append(
                f"{invalid} source reference(s) cited page numbers that do not exist "
                "in the document; those page numbers were removed."
            )
        return summary.model_copy(update={"source_references": cleaned})

    # --- helpers ---------------------------------------------------------------------------------
    def _run_parallel(self, func: Callable[[T], tuple], items: list[T]) -> list[tuple]:
        """Run ``func`` over items in threads, preserving order and request-ID context."""
        if len(items) <= 1:
            return [func(item) for item in items]
        workers = min(self._concurrency, len(items))
        with ThreadPoolExecutor(max_workers=workers) as pool:
            futures = [
                pool.submit(contextvars.copy_context().run, func, item) for item in items
            ]
            return [future.result() for future in futures]

    @staticmethod
    def _sum_usage(usages) -> TokenUsage:
        total = TokenUsage()
        for usage in usages:
            total += usage
        return total
