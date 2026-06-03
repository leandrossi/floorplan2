# Pilot Launch Checklist

## Must Pass

- API boots in staging with `APP_ENV=staging`.
- Web app points at the staging API.
- S3-compatible bucket is private and uploads persist.
- Signed artifact URLs work from the web/admin UI.
- Stripe test checkout creates one paid order.
- Duplicate Stripe webhook delivery is idempotent.
- SMTP confirmation email sends and stores provider message ID.
- Admin token is not the development default and has at least 32 characters.
- `/admin` rejects unauthenticated users.
- API admin endpoints reject missing or bad `X-Admin-Token`.
- Fulfillment status updates create audit events.
- `cd apps/api && .venv/bin/python -m pytest tests` passes.
- `npm --prefix apps/web test` passes.
- `npm --prefix apps/web run typecheck` passes.
- Latest DB backup restore was tested in staging.

## Explicit Pilot Limits

- Planner execution is synchronous.
- No CRM integration.
- No refunds in admin.
- No catalog admin UI.
- No price or paid line-item mutation after payment.
- No public object bucket access.

## Go / No-Go

Go only if every Must Pass item is complete or explicitly accepted as a pilot blocker by the business owner.
