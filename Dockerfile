# Stage 1: Builder
FROM python:3.12-slim-trixie AS builder

# Cioy only the uv binary from Astral's image on ghcr.io; Pinned to v0.14.0
COPY --from=ghcr.io/astral-sh/uv:0.14.0 /uv /uvx /bin/

WORKDIR /app

# Layer 1: Dependencies only (change rarely)
COPY uv.lock pyproject.toml ./

# 3 flags: fail if the lock is stale / skip dev tools / skip own package
RUN uv sync --locked --no-dev --no-install-project

# Layer 2: My packeages (change often)
COPY README.md ./
COPY src/ ./src/
# 3 flags: 2 repeat from above, one makes .env independent of src/
RUN uv sync --locked --no-dev --no-editable
