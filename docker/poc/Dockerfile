FROM ghcr.io/astral-sh/uv:0.12.23@sha256:61d393e44e249f2e4b526b6c7ddcecce245946826e608e11c93ad4f5bba55b21 AS uv

FROM node:24.16.0-bookworm-slim@sha256:2c87ef9bd3c6a3bd4b472b4bec2ce9d16354b0c574f736c476489d09f560a203 AS frontend-build

ENV NEXT_TELEMETRY_DISABLED=1

WORKDIR /app

RUN npm install --global pnpm@10.33.0 \
    && npm cache clean --force

COPY --from=frontend package.json pnpm-lock.yaml ./

RUN pnpm install --frozen-lockfile

COPY --from=frontend . .

RUN APP_RUNTIME=local \
    BACKEND_ORIGIN=http://127.0.0.1:8000 \
    pnpm build

RUN pnpm prune --prod


FROM python:3.12.11-slim-bookworm@sha256:519591d6871b7bc437060736b9f7456b8731f1499a57e22e6c285135ae657bf7 AS backend-build

COPY --from=uv /uv /uvx /usr/local/bin/

ENV UV_PROJECT_ENVIRONMENT=/opt/venv \
    UV_PYTHON_DOWNLOADS=never \
    UV_NO_CACHE=1

WORKDIR /app

COPY --from=backend pyproject.toml uv.lock .python-version ./

RUN uv sync --locked --no-dev --no-install-project

COPY --from=backend app ./app


FROM python:3.12.11-slim-bookworm@sha256:519591d6871b7bc437060736b9f7456b8731f1499a57e22e6c285135ae657bf7 AS runtime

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
