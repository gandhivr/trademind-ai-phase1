# TradeMind AI - Backend Dockerfile
# Multi-stage / optimized Python 3.12 container

FROM python:3.12-slim AS builder

WORKDIR /build

# Install build dependencies for C-extensions (argon2, asyncpg, psycopg2)
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    libpq-dev \
    curl \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir --user -r requirements.txt

# Final runtime image
FROM python:3.12-slim AS runner

WORKDIR /app

# Install runtime libpq and curl for healthcheck
RUN apt-get update && apt-get install -y --no-install-recommends \
    libpq5 \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Create unprivileged user for security
RUN groupadd -r appuser && useradd -r -g appuser appuser

# Copy installed wheels and binaries from builder
COPY --from=builder /root/.local /home/appuser/.local

# Ensure path includes user installed binaries
ENV PATH="/home/appuser/.local/bin:$PATH" \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    ENVIRONMENT=production

# Copy application source code and migrations
COPY --chown=appuser:appuser app/ ./app/
COPY --chown=appuser:appuser alembic/ ./alembic/
COPY --chown=appuser:appuser alembic.ini .
# Offline fallback copies of the NSE/BSE security master lists
COPY --chown=appuser:appuser data/ ./data/

USER appuser

# Hosts such as Render inject PORT; default to 8000 for local docker / docker-compose.
EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD curl -f http://localhost:${PORT:-8000}/health || exit 1

CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers --forwarded-allow-ips='*'"]
