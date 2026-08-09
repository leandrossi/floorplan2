# syntax=docker/dockerfile:1

FROM node:24-alpine AS runtime

ENV NODE_ENV=production \
    PLAYWRIGHT_SKIP_BROWSER_DOWNLOAD=1

WORKDIR /app/apps/web

COPY apps/web/package.json apps/web/package-lock.json ./
RUN npm ci --include=dev --ignore-scripts

COPY apps/web ./
COPY assets /app/assets

ARG NEXT_PUBLIC_API_BASE_URL
ENV NEXT_PUBLIC_API_BASE_URL=${NEXT_PUBLIC_API_BASE_URL}
ARG API_UPSTREAM_HOST
ENV API_UPSTREAM_HOST=${API_UPSTREAM_HOST}
ARG API_UPSTREAM_PROTOCOL=https
ENV API_UPSTREAM_PROTOCOL=${API_UPSTREAM_PROTOCOL}

RUN npm run build \
    && npm prune --omit=dev

ENV PORT=3000

EXPOSE 3000

CMD ["npm", "run", "start"]
