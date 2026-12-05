FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    UPLOAD_DIR=/data/uploads

WORKDIR /app

COPY requirements.txt .
RUN pip install -r requirements.txt

# Run as an unprivileged user; uploads live on a writable volume path.
RUN useradd --system --create-home appuser \
    && mkdir -p /data/uploads \
    && chown -R appuser:appuser /data
COPY app ./app
USER appuser

EXPOSE 8000
VOLUME ["/data/uploads"]

HEALTHCHECK --interval=30s --timeout=3s --start-period=10s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2)"

# Secrets (XAI_API_KEY) are supplied at runtime, never baked into the image.
CMD ["uvicorn", "app.main:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000"]
