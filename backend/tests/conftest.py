"""Shared fixtures: settings, fake LLM, app/client, and sample-document builders."""

import io
import json
from collections.abc import Callable
from pathlib import Path

import pytest
from docx import Document
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app
from app.models.schemas import TokenUsage
from app.services.llm_provider import LLMResult

SUMMARY_JSON = json.dumps(
    {
        "title": "Test Document",
        "overview": "A short test document.",
        "executive_summary": "The document says hello world.",
        "key_points": ["Hello world."],
        "topics": ["Greetings"],
        "action_items": ["Say hello."],
        "keywords": ["hello"],
        "caveats": [],
        "source_references": [{"page": 1, "section": None, "claim": "Hello world."}],
    }
)
NOTES_JSON = json.dumps(
    {
        "summary": "Section notes.",
        "key_facts": ["A fact."],
        "figures_and_dates": [],
        "topics": [],
        "action_items": [],
        "uncertainties": [],
        "references": [],
    }
)


class FakeLLM:
    """Scriptable LLMProvider. ``handler(system, user)`` returns text or raises."""

    model_name = "fake-model"

    def __init__(self, handler: Callable[[str, str], str] | None = None) -> None:
        self.handler = handler or (lambda system, user: SUMMARY_JSON)
        self.calls: list[tuple[str, str]] = []

    def generate(self, system_prompt, user_prompt, **kwargs) -> LLMResult:
        return self.summarize(system_prompt, user_prompt)

    def summarize(self, system_prompt: str, user_prompt: str) -> LLMResult:
        self.calls.append((system_prompt, user_prompt))
        text = self.handler(system_prompt, user_prompt)
        return LLMResult(text=text, usage=TokenUsage(prompt_tokens=10, completion_tokens=5,
                                                     total_tokens=15), model=self.model_name)


def make_pdf(pages: list[str]) -> bytes:
    """Build a minimal valid PDF with one line of text per page."""
    count = len(pages)
    kids = " ".join(f"{4 + 2 * i} 0 R" for i in range(count))
    objects: list[bytes] = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        f"<< /Type /Pages /Kids [{kids}] /Count {count} >>".encode(),
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    for i, text in enumerate(pages):
        objects.append(
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents {5 + 2 * i} 0 R "
            "/Resources << /Font << /F1 3 0 R >> >> >>".encode()
        )
        escaped = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
        stream = f"BT /F1 12 Tf 72 720 Td ({escaped}) Tj ET".encode("latin-1")
        objects.append(b"<< /Length %d >>\nstream\n" % len(stream) + stream + b"\nendstream")

    out = bytearray(b"%PDF-1.4\n")
    offsets = []
    for number, body in enumerate(objects, start=1):
        offsets.append(len(out))
        out += f"{number} 0 obj\n".encode() + body + b"\nendobj\n"
    xref_pos = len(out)
    out += f"xref\n0 {len(objects) + 1}\n".encode() + b"0000000000 65535 f \n"
    for offset in offsets:
        out += f"{offset:010d} 00000 n \n".encode()
    out += (
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n"
    ).encode()
    return bytes(out)


def make_docx(paragraphs: list[str], heading: str | None = None) -> bytes:
    document = Document()
    if heading:
        document.add_heading(heading, level=1)
    for text in paragraphs:
        document.add_paragraph(text)
    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    return Settings(
        _env_file=None,
        upload_dir=tmp_path / "uploads",
        max_upload_bytes=100_000,
        xai_api_key="test-key",
        xai_retry_backoff_seconds=0,
        log_json=False,
        rate_limit_requests_per_minute=1000,
        rate_limit_summarize_per_minute=1000,
    )


@pytest.fixture
def fake_llm() -> FakeLLM:
    return FakeLLM()


@pytest.fixture
def client(settings: Settings, fake_llm: FakeLLM) -> TestClient:
    return TestClient(create_app(settings, llm_provider=fake_llm))


@pytest.fixture
def sample_pdf() -> bytes:
    return make_pdf(["Hello world from page one.", "Second page content here."])
