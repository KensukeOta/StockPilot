FROM node:24-bookworm-slim@sha256:f3690d9da7fcdea20facb2f14f08cbd0f6e442164d8b4bae44f11e850597b48f AS node-runtime

FROM mcr.microsoft.com/playwright:v1.65.2-noble@sha256:d25b33f3d4d72b7cdc149823ebe8ced8df5d9cd2ceb543cfc92e1bfac071d2e5

COPY --from=node-runtime /usr/local/bin/node /usr/local/bin/node

WORKDIR /app

RUN test "$(node --version)" = "v24.23.0" \
    && npm install --global pnpm@10.34.10 \
    && npm cache clean --force

COPY package.json pnpm-lock.yaml ./

RUN pnpm install --frozen-lockfile

COPY playwright.config.ts ./
COPY tests/e2e ./tests/e2e

CMD ["pnpm", "test:e2e"]
