# syntax=docker/dockerfile:1

# Hermadata backend image. Build from backend/:
#   docker build -t hermadata-backend .
# Settings come from the file at $ENV_PATH (mounted at run time, see
# deploy/compose.yml); nothing secret is baked into the image.

FROM python:3.12-slim-bookworm AS build

COPY --from=ghcr.io/astral-sh/uv:0.10 /uv /usr/local/bin/uv
ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never

WORKDIR /src
RUN uv venv /opt/venv
COPY pyproject.toml LICENSE ./
COPY hermadata ./hermadata
RUN --mount=type=cache,target=/root/.cache/uv \
    uv pip install --python /opt/venv/bin/python .


FROM python:3.12-slim-bookworm

LABEL org.opencontainers.image.title="hermadata-backend" \
      org.opencontainers.image.source="https://github.com/samu9/hermadata" \
      org.opencontainers.image.description="Hermadata backend (FastAPI)"

# WeasyPrint needs pango/harfbuzz. The report templates ask for Palatino /
# Times, which resolve to DejaVu Serif: the same font the pm2 host uses.
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        libpango-1.0-0 libpangoft2-1.0-0 libharfbuzz-subset0 \
        fonts-dejavu-core \
    && rm -rf /var/lib/apt/lists/*

# uid 1000 matches the deploy user on the droplet, so the bind-mounted
# app.env and ~/.aws stay readable without changing their permissions.
RUN useradd --uid 1000 --create-home app

COPY --from=build /opt/venv /opt/venv
ENV PATH=/opt/venv/bin:$PATH \
    PYTHONUNBUFFERED=1 \
    LOG_CONFIG=/app/log-configs.json

WORKDIR /app
COPY alembic.ini ./
COPY docker/log-configs.json ./log-configs.json

USER app
EXPOSE 8888

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD ["python", "-c", "import socket; socket.create_connection(('127.0.0.1', 8888), timeout=4).close()"]

# nginx on the host reaches the container through the Docker gateway, not
# 127.0.0.1, so uvicorn would ignore X-Forwarded-For and log the gateway IP.
# Trusting every peer is safe: compose publishes the port on 127.0.0.1 only,
# so nginx is the only thing that can connect.
CMD ["uvicorn", "hermadata.main:app", "--host", "0.0.0.0", "--port", "8888", \
     "--forwarded-allow-ips", "*", \
     "--log-config", "/app/log-configs.json"]
