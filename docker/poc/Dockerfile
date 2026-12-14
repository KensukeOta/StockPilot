FROM ghcr.io/astral-sh/uv:0.13.13@sha256:b22461f453ec935bce4a4c3f81f6a0b108868936a28d19ba268187a561bb27af AS uv

FROM node:24-bookworm-slim@sha256:f3690d9da7fcdea20facb2f14f08cbd0f6e442164d8b4bae44f11e850597b48f AS frontend-build

ENV NEXT_TELEMETRY_DISABLED=1

WORKDIR /app

RUN npm install --global pnpm@10.34.10 \
    && npm cache clean --force

COPY --from=frontend package.json pnpm-lock.yaml ./

RUN pnpm install --frozen-lockfile

COPY --from=frontend . .

RUN APP_RUNTIME=local \
    BACKEND_ORIGIN=http://127.0.0.1:8000 \
    pnpm build

RUN pnpm prune --prod


FROM python:3.12-slim-bookworm@sha256:44cf1793efa7c7a476bb0f2cff81443f4a072c90c1cb127e2924933daa3e8c64 AS backend-build

COPY --from=uv /uv /uvx /usr/local/bin/

ENV UV_PROJECT_ENVIRONMENT=/opt/venv \
    UV_PYTHON_DOWNLOADS=never \
    UV_NO_CACHE=1

WORKDIR /app

COPY --from=backend pyproject.toml uv.lock .python-version ./

RUN uv sync --locked --no-dev --no-install-project

COPY --from=backend app ./app


FROM python:3.12-slim-bookworm@sha256:44cf1793efa7c7a476bb0f2cff81443f4a072c90c1cb127e2924933daa3e8c64 AS runtime

ENV PATH=/opt/venv/bin:$PATH \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    NODE_ENV=production \
    NEXT_TELEMETRY_DISABLED=1

COPY --from=frontend-build /usr/local/bin/node /usr/local/bin/node

RUN groupadd --gid 10001 stockpilot \
    && useradd --uid 10001 \
        --gid 10001 \
        --create-home \
        stockpilot

WORKDIR /app

COPY --from=backend-build /opt/venv /opt/venv
COPY --from=backend-build /app/app /app/backend/app

COPY --from=frontend-build --chown=10001:10001 /app/package.json /app/frontend/package.json
COPY --from=frontend-build --chown=10001:10001 /app/node_modules /app/frontend/node_modules
COPY --from=frontend-build --chown=10001:10001 /app/.next /app/frontend/.next
COPY --from=frontend-build --chown=10001:10001 /app/public /app/frontend/public
COPY --from=frontend-build --chown=10001:10001 /app/next.config.ts /app/frontend/next.config.ts

COPY supervisor.py /app/supervisor.py

USER 10001:10001

EXPOSE 3000

STOPSIGNAL SIGTERM

CMD ["python", "/app/supervisor.py"]
