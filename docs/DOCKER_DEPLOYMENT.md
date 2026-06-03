# Docker Deployment

This stack has two web services and one database:

- `api`: FastAPI, planner wrappers, migrations, file/artifact handling.
- `web`: Next.js customer/admin web app.
- `postgres`: local Docker Postgres for a public demo or staging box. A managed Postgres URL can replace it.

## First Cloud Demo

1. Push the current branch to GitHub.
2. On the Docker host, clone the repo and check out the pushed branch.
3. Copy `deploy/cloud.env.example` to a private `.env.cloud` file on the host.
4. Replace all placeholder secrets and set the real public URLs:

```bash
NEXT_PUBLIC_API_BASE_URL=https://your-api-domain.example/api
CORS_ORIGINS=https://your-web-domain.example
PAYMENT_SUCCESS_URL=https://your-web-domain.example/checkout/return
PAYMENT_CANCEL_URL=https://your-web-domain.example/
```

5. Build and start:

```bash
docker compose --env-file .env.cloud -f docker-compose.cloud.yml build
docker compose --env-file .env.cloud -f docker-compose.cloud.yml up -d
```

6. Seed the product catalog once:

```bash
docker compose --env-file .env.cloud -f docker-compose.cloud.yml exec api python /app/scripts/seed_api_catalog.py --currency EUR
```

7. Smoke test:

```bash
curl https://your-api-domain.example/health
```

Then open the web URL, create a project, upload a floorplan, approve review, generate proposals, and open `/admin`.

## Environment Modes

For a public demo you can keep:

```bash
APP_ENV=development
STORAGE_PROVIDER=local
PAYMENT_PROVIDER=manual
EMAIL_PROVIDER=logging
```

This is useful for letting users try the flow, but uploads and generated artifacts live on the Docker volume.

For staging or production set:

```bash
APP_ENV=staging
STORAGE_PROVIDER=s3
PAYMENT_PROVIDER=stripe
EMAIL_PROVIDER=smtp
```

The API refuses to boot in `staging` or `production` if S3, Stripe, SMTP, `ADMIN_API_TOKEN`, or `ARTIFACT_ACCESS_SECRET` are not configured with real values.

## Required Production Settings

- `DATABASE_URL`: Postgres connection string.
- `CORS_ORIGINS`: deployed web origins only.
- `NEXT_PUBLIC_API_BASE_URL`: deployed API `/api` URL, set before building the web image.
- `ROBOFLOW_API_KEY`: Roboflow workflow key.
- `ADMIN_API_TOKEN` and `ADMIN_WEB_TOKEN`: high-entropy admin tokens.
- `ARTIFACT_ACCESS_SECRET`: high-entropy artifact signing secret.
- `S3_BUCKET`, `S3_REGION`, `S3_ACCESS_KEY_ID`, `S3_SECRET_ACCESS_KEY`: private object storage.
- `STRIPE_SECRET_KEY`, `STRIPE_WEBHOOK_SECRET`: payment provider.
- `SMTP_HOST`, `SMTP_USERNAME`, `SMTP_PASSWORD`, `EMAIL_FROM_ADDRESS`: order email.

## Deploy Order

1. Back up the database before deploying migrations.
2. Pull the new GitHub commit.
3. Rebuild the API and web images. Rebuild web whenever `NEXT_PUBLIC_API_BASE_URL` changes.
4. Start `postgres` first if using the compose-managed DB.
5. Start `api`; it runs `alembic upgrade head` before `uvicorn`.
6. Start `web`.
7. Run the catalog seed if the database is new.
8. Run the smoke test from `docs/PHASE_9_PRODUCTION_RUNBOOK.md`.

## DNS And Routing

Use two public routes:

- Web: `https://your-web-domain.example`
- API: `https://your-api-domain.example`

Point `NEXT_PUBLIC_API_BASE_URL` to the API route with `/api` at the end. Point `CORS_ORIGINS` to the web route without a trailing slash.
