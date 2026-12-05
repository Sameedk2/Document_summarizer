import json

import pytest

from app.core.config import Settings
from app.main import create_app
from tests.conftest import SUMMARY_JSON, FakeLLM, make_docx, make_pdf
from fastapi.testclient import TestClient

UPLOAD = "/api/v1/documents/upload"


def upload(client, name="doc.pdf", content=None, mime="application/pdf"):
    content = content if content is not None else make_pdf(["Hello world from page one."])
    return client.post(UPLOAD, files={"file": (name, content, mime)})


def test_successful_pdf_upload(client):
    response = upload(client, content=make_pdf(["Page one text.", "Page two text."]))
    assert response.status_code == 201
    body = response.json()
    assert body["filename"] == "doc.pdf"
    assert body["file_type"] == "pdf"
    assert body["page_count"] == 2
    assert body["status"] == "uploaded"
    assert body["character_count"] > 0 and body["size_bytes"] > 0
    assert body["document_id"]


@pytest.mark.parametrize(
    ("name", "content", "mime", "file_type"),
    [
        ("a.docx", make_docx(["Word text."]), "application/vnd.openxmlformats-officedocument.wordprocessingml.document", "docx"),
        ("a.txt", b"Plain text.", "text/plain", "txt"),
        ("a.md", b"# Heading\n\nText.", "text/markdown", "markdown"),
    ],
)
def test_other_supported_uploads(client, name, content, mime, file_type):
    response = upload(client, name, content, mime)
    assert response.status_code == 201
    assert response.json()["file_type"] == file_type
    assert response.json()["page_count"] is None


def test_upload_never_exposes_filesystem_paths_and_stores_by_uuid(client, settings):
    response = upload(client, name="../../etc/evil.pdf")
    body = response.json()
    assert body["filename"] == "evil.pdf"
    assert str(settings.upload_dir) not in response.text and "/" not in body["filename"]
    stored = [p.name for p in settings.upload_dir.iterdir()]
    assert stored == [f"{body['document_id']}.pdf"]


def test_unsupported_file_type(client):
    response = upload(client, "malware.exe", b"MZ...", "application/octet-stream")
    assert response.status_code == 415
    assert response.json()["error"]["code"] == "UNSUPPORTED_FILE_TYPE"


def test_oversized_file(client):
    response = upload(client, "big.txt", b"a" * 100_001, "text/plain")
    assert response.status_code == 413
    assert response.json()["error"]["code"] == "DOCUMENT_TOO_LARGE"


def test_empty_file(client):
    response = upload(client, "empty.txt", b"", "text/plain")
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "EMPTY_FILE"


def test_spoofed_pdf_is_rejected(client):
    response = upload(client, "fake.pdf", b"<html>not a pdf</html>", "application/pdf")
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "INVALID_FILE_CONTENT"


def test_corrupt_pdf(client):
    response = upload(client, "bad.pdf", b"%PDF-1.4 garbage garbage", "application/pdf")
    assert response.status_code == 422
    assert response.json()["error"]["code"] in {"CORRUPT_DOCUMENT", "TEXT_EXTRACTION_FAILED"}


def test_missing_file_part_is_validation_error(client):
    response = client.post(UPLOAD)
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


def test_get_document_and_missing_document(client):
    document_id = upload(client).json()["document_id"]
    assert client.get(f"/api/v1/documents/{document_id}").json()["document_id"] == document_id

    missing = client.get("/api/v1/documents/3f2b8c1e-5a7d-4e0b-9c63-1d2f4a8b9e10")
    assert missing.status_code == 404
    assert missing.json()["error"]["code"] == "DOCUMENT_NOT_FOUND"


def test_invalid_document_id(client):
    response = client.get("/api/v1/documents/not-a-uuid")
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "INVALID_DOCUMENT_ID"


def test_summarize_and_retrieve_summary(client, fake_llm):
    document_id = upload(client).json()["document_id"]
    assert client.get(f"/api/v1/documents/{document_id}/summary").status_code == 404

    response = client.post(
        f"/api/v1/documents/{document_id}/summarize",
        json={"length": "short", "style": "executive", "include_topics": False},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["summary"]["title"] == "Test Document"
    assert body["summary"]["topics"] == []
    assert body["options"]["style"] == "executive"
    assert body["metadata"]["strategy"] == "single_pass"
    assert body["metadata"]["model"] == "fake-model"

    stored = client.get(f"/api/v1/documents/{document_id}/summary")
    assert stored.status_code == 200 and stored.json()["summary"] == body["summary"]
    assert client.get(f"/api/v1/documents/{document_id}").json()["status"] == "completed"


def test_summarize_without_body_uses_defaults(client):
    document_id = upload(client).json()["document_id"]
    response = client.post(f"/api/v1/documents/{document_id}/summarize")
    assert response.status_code == 200
    assert response.json()["options"]["length"] == "medium"


@pytest.mark.parametrize(
    "payload",
    [{"length": "enormous"}, {"style": "sarcastic"}, {"include_topics": "maybe"}, {"bogus": 1}],
)
def test_invalid_summarization_options(client, payload):
    document_id = upload(client).json()["document_id"]
    response = client.post(f"/api/v1/documents/{document_id}/summarize", json=payload)
    assert response.status_code == 422
    error = response.json()["error"]
    assert error["code"] == "VALIDATION_ERROR" and error["details"]


def test_validation_errors_do_not_echo_input_values(client):
    document_id = upload(client).json()["document_id"]
    response = client.post(
        f"/api/v1/documents/{document_id}/summarize", json={"length": "SECRET-VALUE-123"}
    )
    assert "SECRET-VALUE-123" not in response.text


def test_summarize_missing_document(client):
    response = client.post("/api/v1/documents/3f2b8c1e-5a7d-4e0b-9c63-1d2f4a8b9e10/summarize")
    assert response.status_code == 404


def test_malformed_ai_output_returns_502_and_marks_failed(settings):
    app_client = TestClient(create_app(settings, llm_provider=FakeLLM(lambda s, u: "nonsense")))
    document_id = upload(app_client).json()["document_id"]
    response = app_client.post(f"/api/v1/documents/{document_id}/summarize")
    assert response.status_code == 502
    assert response.json()["error"]["code"] == "AI_RESPONSE_INVALID"
    meta = app_client.get(f"/api/v1/documents/{document_id}").json()
    assert meta["status"] == "failed" and meta["last_error_code"] == "AI_RESPONSE_INVALID"


def test_missing_api_key_returns_503_without_leaking_details(tmp_path):
    settings = Settings(_env_file=None, upload_dir=tmp_path, xai_api_key=None, log_json=False)
    app_client = TestClient(create_app(settings))  # real XAIService, no key
    document_id = upload(app_client).json()["document_id"]
    response = app_client.post(f"/api/v1/documents/{document_id}/summarize")
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "CONFIGURATION_ERROR"
    assert "XAI_API_KEY" not in response.text


def test_unexpected_error_returns_generic_500_without_internals(settings):
    def boom(system, user):
        raise RuntimeError("database password is hunter2")

    app_client = TestClient(create_app(settings, llm_provider=FakeLLM(boom)),
                            raise_server_exceptions=False)
    document_id = upload(app_client).json()["document_id"]
    response = app_client.post(f"/api/v1/documents/{document_id}/summarize")
    assert response.status_code == 500
    assert response.json()["error"]["code"] == "INTERNAL_ERROR"
    assert "hunter2" not in response.text and "Traceback" not in response.text
    assert response.headers["X-Request-ID"]


def test_document_can_be_resummarized_after_failure(settings):
    state = {"fail": True}

    def handler(system, user):
        return "nonsense" if state["fail"] else SUMMARY_JSON

    app_client = TestClient(create_app(settings, llm_provider=FakeLLM(handler)))
    document_id = upload(app_client).json()["document_id"]
    assert app_client.post(f"/api/v1/documents/{document_id}/summarize").status_code == 502
    state["fail"] = False
    assert app_client.post(f"/api/v1/documents/{document_id}/summarize").status_code == 200


def test_rate_limit_returns_429_with_retry_after(tmp_path):
    settings = Settings(_env_file=None, upload_dir=tmp_path, xai_api_key="k", log_json=False,
                        rate_limit_requests_per_minute=2, rate_limit_summarize_per_minute=1)
    app_client = TestClient(create_app(settings, llm_provider=FakeLLM()))
    assert app_client.get("/api/v1/documents/not-a-uuid").status_code == 400
    assert app_client.get("/api/v1/documents/not-a-uuid").status_code == 400
    limited = app_client.get("/api/v1/documents/not-a-uuid")
    assert limited.status_code == 429
    assert limited.json()["error"]["code"] == "RATE_LIMIT_EXCEEDED"
    assert int(limited.headers["Retry-After"]) >= 1
    assert app_client.get("/health").status_code == 200  # health is never limited
