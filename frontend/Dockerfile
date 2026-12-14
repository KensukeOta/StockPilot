FROM node:24-bookworm-slim@sha256:f3690d9da7fcdea20facb2f14f08cbd0f6e442164d8b4bae44f11e850597b48f
WORKDIR /app
RUN npm install --global pnpm@10.34.10 && npm cache clean --force
COPY package.json pnpm-lock.yaml ./
RUN pnpm install --frozen-lockfile
COPY . .
RUN chown -R node:node /app

USER node

CMD ["pnpm", "exec", "next", "dev", "--hostname", "0.0.0.0"]
