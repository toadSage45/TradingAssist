# syntax=docker/dockerfile:1.10
# Two targets from one lockfile (Phase 0.13):
#   execution: slim engine image (no research/ML/LLM packages; checked in CI gate 4)
#   research:  adds the `research` dependency group
# Build: docker build --target execution -t tradeassist-exec .
ARG PYTHON_IMAGE=python:3.14-slim
ARG UV_IMAGE=ghcr.io/astral-sh/uv:0.13.8

FROM ${UV_IMAGE} AS uv

FROM ${PYTHON_IMAGE} AS base
ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_FROZEN=1 \
    UV_PYTHON_DOWNLOADS=never \
    UV_PROJECT_ENVIRONMENT=/app/.venv \
    PYTHONUNBUFFERED=1 \
    TZ=Asia/Kolkata
COPY --from=uv /uv /usr/local/bin/uv
WORKDIR /app

FROM base AS execution-build
RUN --mount=type=cache,target=/root/.cache/uv \
    --mount=type=bind,source=uv.lock,target=uv.lock \
    --mount=type=bind,source=pyproject.toml,target=pyproject.toml \
    uv sync --no-default-groups --no-install-project
COPY pyproject.toml uv.lock README.md ./
COPY src ./src
RUN --mount=type=cache,target=/root/.cache/uv uv sync --no-default-groups --no-editable

FROM base AS research-build
RUN --mount=type=cache,target=/root/.cache/uv \
    --mount=type=bind,source=uv.lock,target=uv.lock \
    --mount=type=bind,source=pyproject.toml,target=pyproject.toml \
    uv sync --no-default-groups --group research --no-install-project
COPY pyproject.toml uv.lock README.md ./
COPY src ./src
RUN --mount=type=cache,target=/root/.cache/uv uv sync --no-default-groups --group research --no-editable

FROM base AS runtime
RUN groupadd --gid 10001 app \
    && useradd --uid 10001 --gid app --no-create-home --shell /usr/sbin/nologin app
ENV PATH=/app/.venv/bin:$PATH
COPY config ./config
COPY migrations ./migrations
COPY alembic.ini ./
USER 10001:10001
EXPOSE 8080

FROM runtime AS research
COPY --from=research-build --chown=10001:10001 /app/.venv /app/.venv
ENTRYPOINT ["python", "-m", "tradeassist.apps.research"]

FROM runtime AS execution
COPY --from=execution-build --chown=10001:10001 /app/.venv /app/.venv
HEALTHCHECK --interval=15s --timeout=3s --start-period=20s --retries=3 \
    CMD ["python", "-c", "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8080/healthz', timeout=2).status == 200 else 1)"]
ENTRYPOINT ["python", "-m", "tradeassist.apps.execution"]
