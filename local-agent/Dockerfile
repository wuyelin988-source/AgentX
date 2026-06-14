# Agent X Backend - Production Docker Image
# Multi-stage: install deps in build stage, minimal runtime

# ---- Build Stage ----
FROM python:3.11-slim AS builder

WORKDIR /build

COPY backend/requirements.txt .
RUN pip install --no-cache-dir --user -r requirements.txt

# ---- Runtime Stage ----
FROM python:3.11-slim

ARG VERSION=0.2.0
LABEL org.opencontainers.image.title="Agent X Backend"
LABEL org.opencontainers.image.version=$VERSION
LABEL org.opencontainers.image.description="AI Desktop Agent Backend Service"
LABEL org.opencontainers.image.licenses="Proprietary"

# Create non-root user
RUN groupadd -r agentx && useradd -r -g agentx -d /app agentx

WORKDIR /app

# Copy Python packages from builder
COPY --from=builder /root/.local /root/.local
ENV PATH=/root/.local/bin:$PATH

# Copy backend code
COPY backend/ .

# Create data directories
RUN mkdir -p /data /data/workspace /data/skills /data/memory && \
    chown -R agentx:agentx /app /data

USER agentx

EXPOSE 18721

HEALTHCHECK --interval=30s --timeout=10s --start-period=10s --retries=3 \
  CMD python -c "import httpx; r = httpx.get('http://127.0.0.1:18721/api/health'); r.raise_for_status()" || exit 1

CMD ["python", "main.py", "--port", "18721", "--agent-dir", "/data"]
