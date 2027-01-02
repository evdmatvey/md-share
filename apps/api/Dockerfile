FROM oven/bun:1.5.0 AS build
WORKDIR /app
ENV CI=true
# Prisma's configuration needs a URL during generation, not a running database.
ENV DATABASE_URL=postgresql://build:build@localhost:5432/build
COPY package.json bun.lock bunfig.toml tsconfig.base.json ./
COPY apps/api/package.json apps/api/package.json
COPY apps/web/package.json apps/web/package.json
COPY packages/contracts/package.json packages/contracts/package.json
COPY packages/ui-kit/package.json packages/ui-kit/package.json
COPY apps/api/prisma apps/api/prisma
COPY apps/api/prisma.config.ts apps/api/prisma.config.ts
COPY packages/contracts packages/contracts
RUN bun install --frozen-lockfile
COPY apps/api apps/api
RUN bun run --filter @md-share/contracts build \
    && bun run --filter @md-share/api prisma:generate \
    && bun run --filter @md-share/api build

FROM oven/bun:1.5.0 AS runtime
WORKDIR /app
ENV NODE_ENV=production PORT=3000
# Keep Prisma CLI in this image: the migration job uses exactly this release.
COPY --from=build --chown=bun:bun /app/node_modules ./node_modules
COPY --from=build --chown=bun:bun /app/package.json ./package.json
COPY --from=build --chown=bun:bun /app/packages/contracts ./packages/contracts
COPY --from=build --chown=bun:bun /app/apps/api ./apps/api
USER bun
WORKDIR /app/apps/api
EXPOSE 3000
CMD ["bun", "dist/main.js"]
