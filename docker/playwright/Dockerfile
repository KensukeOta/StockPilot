FROM node:24.16.0-bookworm-slim@sha256:2c87ef9bd3c6a3bd4b472b4bec2ce9d16354b0c574f736c476489d09f560a203 AS node-runtime

FROM mcr.microsoft.com/playwright:v1.65.2-noble@sha256:d25b33f3d4d72b7cdc149823ebe8ced8df5d9cd2ceb543cfc92e1bfac071d2e5

COPY --from=node-runtime /usr/local/bin/node /usr/local/bin/node

WORKDIR /app

RUN test "$(node --version)" = "v24.16.0" \
    && npm install --global pnpm@10.33.0 \
    && npm cache clean --force

COPY package.json pnpm-lock.yaml ./

RUN pnpm install --frozen-lockfile

COPY playwright.config.ts ./
COPY tests/e2e ./tests/e2e

CMD ["pnpm", "test:e2e"]
