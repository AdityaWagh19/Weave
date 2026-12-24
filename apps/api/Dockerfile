# WEAVE R1 API image (optional; Docker was not available in the dev environment)
FROM ghcr.io/astral-sh/uv:0.9.24 AS uv
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_LINK_MODE=copy \
    WEAVE_API_HOST=0.0.0.0 \
    WEAVE_API_PORT=8000 \
    WEAVE_DATABASE_URL=postgresql://weave:weave@postgres:5432/weave \
    WEAVE_ARTIFACT_ROOT=/data/artifacts

COPY --from=uv /uv /uvx /bin/

WORKDIR /app
COPY pyproject.toml uv.lock ./
COPY packages ./packages
COPY apps/api ./apps/api
RUN uv sync --frozen --no-dev

EXPOSE 8000
CMD ["/app/.venv/bin/python", "-m", "uvicorn", "weave_api.main:app", "--host", "0.0.0.0", "--port", "8000"]
