# Phase 9 Production Hardening Runbook

## Runtime Environments

Local development may use:

- `APP_ENV=development`
- `STORAGE_PROVIDER=local`
- `PAYMENT_PROVIDER=manual`
- `EMAIL_PROVIDER=logging`
- `PLANNER_EXECUTION_MODE=sync`

Staging and production must use:

- `APP_ENV=staging` or `APP_ENV=production`
- `STORAGE_PROVIDER=s3`
- `PAYMENT_PROVIDER=stripe`
- `EMAIL_PROVIDER=smtp`
- high-entropy `ADMIN_API_TOKEN`
- high-entropy `ARTIFACT_ACCESS_SECRET`

The API validates this at boot through `Settings.validate_runtime()`.

## Storage

Use an S3-compatible private bucket. Required settings:

- `S3_BUCKET`
- `S3_REGION`
- `S3_ACCESS_KEY_ID`
- `S3_SECRET_ACCESS_KEY`
- optional `S3_ENDPOINT_URL` for non-AWS-compatible providers
- optional `S3_FORCE_PATH_STYLE=true` for MinIO/most S3-compatible vendors

Buckets should block public access. The app serves artifacts through signed `/api/artifacts/{artifact_id}/content` URLs, so the frontend does not require public object URLs.

## Payments

Use Stripe in staging/production:

- `PAYMENT_PROVIDER=stripe`
- `STRIPE_SECRET_KEY`
- `STRIPE_WEBHOOK_SECRET`
- `PAYMENT_SUCCESS_URL`
- `PAYMENT_CANCEL_URL`

Webhook endpoint:

```text
/api/webhooks/payments/stripe
```

Required staging check: one successful test checkout creates exactly one paid order, and duplicate webhook delivery does not create a second order.

## Email

Use SMTP in staging/production:

- `EMAIL_PROVIDER=smtp`
- `EMAIL_FROM_ADDRESS`
- `SMTP_HOST`
- `SMTP_PORT`
- `SMTP_USERNAME`
- `SMTP_PASSWORD`
- `SMTP_USE_TLS=true`

Failed sends must remain visible in admin order detail and must be resendable.

## Planner Execution

For the pilot, `PLANNER_EXECUTION_MODE=sync` is the only implemented mode. This keeps operational behavior simple while preserving the existing polling contract. If planner latency becomes unacceptable, add a worker-backed mode as a separate phase.

## Backups And Restore

Before every deployment that includes migrations:

```bash
DATABASE_URL=postgresql://... scripts/backup_api_db.sh
```

Restore rehearsal in staging:

```bash
DATABASE_URL=postgresql://... BACKUP_FILE=backups/<file>.dump scripts/restore_api_db.sh
```

Pilot readiness requires one tested staging restore from the latest backup format.

## Privacy And Retention

Pilot default:

- Keep paid order, checkout, and email audit records for accounting/support.
- Keep uploaded floorplans and generated artifacts only while needed for fulfillment/support.
- Delete abandoned project uploads after 30 days unless manually retained.
- Do not log payment card data, webhook raw secrets, SMTP credentials, admin tokens, or uploaded file bytes.

Customer copy must say that plans are stored to generate the recommendation and support order fulfillment.

## Security Baseline

Before pilot:

- Production-like env rejects local storage, manual payments, logging email, and default admin/artifact secrets.
- CORS only includes deployed web origins.
- Admin routes require `X-Admin-Token` in the API and `/admin` route middleware in web.
- Payment webhooks verify provider signatures.
- Artifact buckets are private; artifact access goes through signed API URLs.
- Uploads are limited to PDF/PNG/JPEG and invalid files are not processed.
- Request logs include request IDs and status but not sensitive payloads.

## Staging Smoke Test

1. Create a self-serve project from the web app.
2. Upload a sample floorplan.
3. Run analysis and approve review.
4. Generate proposals, select one, and create final price.
5. Complete Stripe test checkout.
6. Confirm exactly one paid order exists.
7. Confirm SMTP email attempt is `sent` with provider ID.
8. Open `/admin`, inspect the order and project detail.
9. Update fulfillment status and confirm an audit event exists.
10. Open at least one generated artifact through the signed API URL.
