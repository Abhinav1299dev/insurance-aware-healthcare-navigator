# Stage 1: build the React frontend
FROM node:25-alpine AS web
WORKDIR /web
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

# Stage 2: FastAPI backend serving the API and the built frontend
FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 tesseract-ocr \
    && rm -rf /var/lib/apt/lists/*

# Run as an unprivileged user; it owns only the data directory.
RUN useradd --create-home --uid 10001 app \
    && mkdir -p /data/uploads /data/models \
    && chown -R app:app /data

WORKDIR /app
COPY backend/requirements.txt backend/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt
COPY backend/ backend/
COPY --from=web /web/dist frontend/dist

ENV UPLOAD_DIR=/data/uploads \
    MODEL_DIR=/data/models \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    LOG_FORMAT=json \
    FORWARDED_ALLOW_IPS=127.0.0.1
VOLUME /data
USER app
EXPOSE 8000

# Readiness probe: database reachable and ranker loaded (no curl in the slim image).
HEALTHCHECK --interval=30s --timeout=5s --start-period=60s --retries=3 \
    CMD ["python", "-c", "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/api/health/ready', timeout=4).status == 200 else 1)"]

# --proxy-headers: trust X-Forwarded-For from FORWARDED_ALLOW_IPS (set it to your
# proxy's address) so login throttling and the audit log see the real client IP.
CMD ["uvicorn", "app.main:app", "--app-dir", "backend", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers"]
