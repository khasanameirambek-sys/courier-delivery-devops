# ---------- 1-кезең: тәуелділіктерді жинау ----------
FROM python:3.12.8-slim-bookworm AS builder

ENV PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1
WORKDIR /build

# requirements.txt бөлек көшіріледі: код өзгергенде бұл қабат кэштен алынады
COPY requirements.txt .
RUN pip install --prefix=/install -r requirements.txt

# ---------- 2-кезең: жеңіл runtime бейнесі ----------
FROM python:3.12.8-slim-bookworm

LABEL org.opencontainers.image.title="courier-delivery-api" \
      org.opencontainers.image.description="Курьерлік жеткізу қызметінің АЖ (СӨЖ №15, нұсқа 17)"

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    APP_VERSION=1.0.0

# curl — HEALTHCHECK үшін; non-root пайдаланушы appuser
RUN apt-get update \
    && apt-get install -y --no-install-recommends curl \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd --system --gid 1001 appuser \
    && useradd --system --uid 1001 --gid appuser --no-create-home appuser

WORKDIR /app
COPY --from=builder /install /usr/local
COPY --chown=appuser:appuser app ./app
COPY --chown=appuser:appuser wsgi.py .

USER appuser
EXPOSE 8000

HEALTHCHECK --interval=15s --timeout=3s --start-period=10s --retries=3 \
    CMD curl -fsS http://localhost:8000/health || exit 1

CMD ["gunicorn", "--bind", "0.0.0.0:8000", "--workers", "2", \
     "--access-logfile", "-", "--error-logfile", "-", "wsgi:app"]
