# ---- Stage 1: builder image ----
FROM python:3.12-slim-trixie AS builder

# Copy only the uv binary from Astral's image on ghcr.io; Pinned to v0.14.0
COPY --from=ghcr.io/astral-sh/uv:0.14.0 /uv /bin/uv

WORKDIR /app

# Layer 1: Dependencies only (change rarely)
COPY uv.lock pyproject.toml ./

# 3 flags: fail if the lock is stale / skip dev tools / skip own package
RUN uv sync --locked --no-dev --no-install-project

# Layer 2: My package (change often)
COPY README.md ./
COPY src/ ./src/
# 3 flags: 2 repeat from above, one makes .venv independent of src/
RUN uv sync --locked --no-dev --no-editable


# ---- Stage 2: runtime ----
# Same base image as the builder, so .venv finds Python at the same path
FROM python:3.12-slim-trixie

# Create the group first, then the user, both with ID 1000
RUN groupadd --gid 1000 appservice \
  && useradd --uid 1000 --gid 1000 --create-home appservice

WORKDIR /app

# Take only the finished environment from stage 1
COPY --from=builder /app/.venv/ /app/.venv/ 

# Put the .venv commands first, so `python` means the .venv one
ENV PATH="/app/.venv/bin:$PATH"

# Create /data owned by the app user, so a new named volume is writable.
RUN mkdir /data && chown appservice:appservice /data

# Commit SHA, passed in at build time. Kept late because it changes on every commit.
ARG IMAGE_SHA=""
ENV IMAGE_SHA=$IMAGE_SHA

USER 1000
