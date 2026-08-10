# syntax=docker/dockerfile:1

FROM node:24-bookworm-slim AS runtime

ENV NODE_ENV=production \
    PLAYWRIGHT_SKIP_BROWSER_DOWNLOAD=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app/apps/api:/app/src:/app/packages/planner:/app/vendor/acala_engine/src

RUN apt-get update \
    && apt-get install -y --no-install-recommends build-essential libglib2.0-0 libgl1 python3 python3-pip python3-venv \
    && rm -rf /var/lib/apt/lists/* \
    && python3 -m venv /opt/venv

ENV PATH=/opt/venv/bin:$PATH

WORKDIR /app

COPY requirements.txt ./requirements.txt
COPY apps/api/requirements.txt ./apps/api/requirements.txt
COPY vendor/acala_engine ./vendor/acala_engine
RUN pip install --upgrade pip \
    && pip install -r apps/api/requirements.txt

WORKDIR /app/apps/web

COPY apps/web/package.json apps/web/package-lock.json ./
RUN npm ci --include=dev --ignore-scripts

COPY apps/web ./
COPY assets /app/assets
COPY apps/api /app/apps/api
COPY config /app/config
COPY packages /app/packages
COPY scripts /app/scripts
COPY src /app/src
COPY run_final_pipeline.py run_workflow_final.py roboflow_workflow_common.py /app/

ARG NEXT_PUBLIC_API_BASE_URL
ENV NEXT_PUBLIC_API_BASE_URL=${NEXT_PUBLIC_API_BASE_URL}
ARG NEXT_PUBLIC_SENTRY_DSN
ENV NEXT_PUBLIC_SENTRY_DSN=${NEXT_PUBLIC_SENTRY_DSN}
ARG NEXT_PUBLIC_SENTRY_ENVIRONMENT=preview
ENV NEXT_PUBLIC_SENTRY_ENVIRONMENT=${NEXT_PUBLIC_SENTRY_ENVIRONMENT}
ARG API_UPSTREAM_HOST
ENV API_UPSTREAM_HOST=${API_UPSTREAM_HOST}
ARG API_UPSTREAM_PROTOCOL=https
ENV API_UPSTREAM_PROTOCOL=${API_UPSTREAM_PROTOCOL}

RUN npm run build \
    && npm prune --omit=dev

RUN chmod +x start-preview.sh

ENV PORT=3000

EXPOSE 3000

CMD ["./start-preview.sh"]
