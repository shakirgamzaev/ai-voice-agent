# Build from the repository root: docker build -f Frontend/Widget/Dockerfile -t mira-widget Frontend
FROM node:24-bookworm-slim AS workspace
WORKDIR /app
COPY package.json package-lock.json ./
COPY Widget/package.json ./Widget/
COPY Dashboard/package.json ./Dashboard/
COPY packages/ui/package.json ./packages/ui/

FROM workspace AS build
COPY Widget/vite.config.ts Widget/tsconfig.json ./Widget/
RUN --mount=type=cache,target=/root/.npm npm ci --workspace widget --include=dev --no-audit --no-fund
COPY Widget/src ./Widget/src
COPY packages/ui/src ./packages/ui/src
COPY Widget/static ./Widget/static
# SvelteKit validates the URL during build analysis. ECS supplies the real URL at runtime.
RUN FASTAPI_BASE_URL=http://fastapi.invalid npm run build --workspace widget

FROM workspace AS runtime
ENV NODE_ENV=production \
    HOST=0.0.0.0 \
    PORT=3000
RUN --mount=type=cache,target=/root/.npm npm ci --workspace widget --omit=dev --ignore-scripts --no-audit --no-fund
WORKDIR /app/Widget
COPY --from=build /app/Widget/build ./build
USER node
EXPOSE 3000
CMD ["node", "build/index.js"]
