FROM python:3.13-slim AS build
RUN pip install --no-cache-dir uv
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never
WORKDIR /srv
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev

FROM python:3.13-slim
RUN useradd --system --no-create-home ctip
WORKDIR /srv
COPY --from=build /srv/.venv .venv
COPY alembic.ini ./
COPY alembic alembic
COPY app app
ENV PATH=/srv/.venv/bin:$PATH PYTHONUNBUFFERED=1
USER ctip
EXPOSE 8000
# The API is only reachable through the nginx container, which sets X-Forwarded-For itself.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "2", "--proxy-headers", "--forwarded-allow-ips", "*"]
