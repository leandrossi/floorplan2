# syntax=docker/dockerfile:1

FROM python:3.11-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PYTHONPATH=/app/apps/api:/app/src:/app/packages/planner:/app/vendor/acala_engine/src

WORKDIR /app

RUN apt-get update \
    && apt-get install -y --no-install-recommends build-essential libglib2.0-0 libgl1 \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt ./requirements.txt
COPY apps/api/requirements.txt ./apps/api/requirements.txt
COPY vendor/acala_engine ./vendor/acala_engine
RUN pip install --upgrade pip \
    && pip install -r apps/api/requirements.txt

COPY apps/api ./apps/api
COPY config ./config
COPY packages ./packages
COPY run_final_pipeline.py run_workflow_final.py roboflow_workflow_common.py ./
COPY scripts ./scripts
COPY src ./src

WORKDIR /app/apps/api

RUN chmod +x docker-entrypoint.sh

ENV API_HOST=0.0.0.0 \
    API_PORT=8000 \
    PORT=8000

EXPOSE 8000

CMD ["./docker-entrypoint.sh"]
