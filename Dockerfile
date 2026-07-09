# syntax=docker/dockerfile:1

# --- builder ---------------------------------------------------------------
FROM python:3.11-slim AS builder

WORKDIR /build

RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

COPY pyproject.toml README.md ./
COPY app ./app
COPY corpus ./corpus

# Editable install is fine at build time; the runtime stage only copies the
# resulting virtual environment, not the build context.
RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir .

# --- runtime -----------------------------------------------------------------
FROM python:3.11-slim AS runtime

RUN groupadd --system appuser && useradd --system --gid appuser --create-home appuser

COPY --from=builder /opt/venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH" \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app
COPY app ./app
COPY corpus ./corpus

RUN chown -R appuser:appuser /app
USER appuser

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=3s --start-period=5s \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/health', timeout=2)" || exit 1

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
