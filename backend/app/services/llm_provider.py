"""Provider-neutral LLM interface. Business logic depends on this, not on xAI."""

from dataclasses import dataclass, field
from typing import Protocol

from app.models.schemas import TokenUsage


@dataclass(frozen=True, slots=True)
class LLMResult:
    text: str
    usage: TokenUsage = field(default_factory=TokenUsage)
    model: str = ""


class LLMProvider(Protocol):
    """Implement this to add another provider (OpenAI, Anthropic, local, ...)."""

    @property
    def model_name(self) -> str: ...

    def generate(
        self,
        system_prompt: str,
        user_prompt: str,
        *,
        temperature: float | None = None,
        max_tokens: int | None = None,
        json_mode: bool = False,
    ) -> LLMResult:
        """General-purpose completion."""
        ...

    def summarize(self, system_prompt: str, user_prompt: str) -> LLMResult:
        """Completion tuned for faithful, JSON-structured summarisation."""
        ...
