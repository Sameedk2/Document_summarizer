import pytest
from pydantic import ValidationError

from app.models.schemas import (
    SourceReference,
    StructuredSummary,
    SummarizationOptions,
    SummaryLength,
    SummaryStyle,
    TokenUsage,
)


def test_options_defaults():
    options = SummarizationOptions()
    assert options.length is SummaryLength.MEDIUM
    assert options.style is SummaryStyle.PROFESSIONAL
    assert options.include_key_points and options.include_action_items


@pytest.mark.parametrize("payload", [{"length": "huge"}, {"style": "pirate"}, {"lenght": "short"}])
def test_options_reject_invalid_values_and_unknown_fields(payload):
    with pytest.raises(ValidationError):
        SummarizationOptions(**payload)


def test_summary_requires_core_fields():
    with pytest.raises(ValidationError):
        StructuredSummary(title="", overview="o", executive_summary="e")
    with pytest.raises(ValidationError):
        StructuredSummary(title="t", overview="o")


def test_summary_list_fields_default_to_empty_and_strip_whitespace():
    summary = StructuredSummary(title="  T  ", overview="o", executive_summary="e")
    assert summary.title == "T"
    assert summary.key_points == [] and summary.source_references == []


def test_source_reference_page_must_be_positive():
    with pytest.raises(ValidationError):
        SourceReference(page=0, claim="x")
    assert SourceReference(page=None, claim="x").page is None


def test_token_usage_addition():
    total = TokenUsage(prompt_tokens=1, completion_tokens=2, total_tokens=3) + TokenUsage(
        prompt_tokens=4, completion_tokens=5, total_tokens=9
    )
    assert total.total_tokens == 12 and total.prompt_tokens == 5
