# CubiCasa on Cloudflare R2 — MVP runbook

This MVP keeps CubiCasa out of Git and Docker images.

- **Cloudflare R2** stores the source ZIP.
- The **API** reads an extracted copy from a persistent filesystem path.
- Git stores only code, docs, configs, scripts, and small fixtures.

## Current R2 object

```text
Bucket: floorplan2-assets-mvp
Key:    datasets/cubicasa5k/raw/cubicasa5k.zip
Size:   5,469,495,706 bytes
```

Do not upload both the ZIP and the extracted dataset to the R2 free tier. The
local `.data/cubicasa5k` folder is roughly twice the ZIP size once extracted.

## Required local/admin tool

Use `rclone` for the large ZIP upload/download. Wrangler is not appropriate for
this file because it is limited to much smaller single-object uploads.

The expected rclone remote name is:

```text
r2
```

Verify the object:

```bash
rclone ls r2:floorplan2-assets-mvp/datasets/cubicasa5k/raw/
```

Expected output includes:

```text
5469495706 cubicasa5k.zip
```

## Local bootstrap

From the repository root:

```bash
CUBICASA_BOOTSTRAP_ROOT=.data/cubicasa5k \
  scripts/bootstrap_cubicasa_r2.sh
```

The API default in development already points to:

```env
CUBICASA_DATA_ROOT=.data/cubicasa5k/cubicasa5k
```

## Cloud/VPS bootstrap

Use a host directory as the API data volume. Recommended:

```env
API_DATA_ROOT=/opt/floorplan2/api-data
CUBICASA_DATA_ROOT=/data/cubicasa5k/cubicasa5k
```

On the host, populate the directory before starting the API:

```bash
sudo mkdir -p /opt/floorplan2/api-data
sudo chown -R "$USER":"$USER" /opt/floorplan2/api-data

CUBICASA_BOOTSTRAP_ROOT=/opt/floorplan2/api-data/cubicasa5k \
  scripts/bootstrap_cubicasa_r2.sh
```

Then start the cloud stack:

```bash
docker compose --env-file .env.cloud -f docker-compose.cloud.yml up -d --build
```

## Environment variables

For the app/runtime:

```env
CUBICASA_DATA_ROOT=/data/cubicasa5k/cubicasa5k
```

For the bootstrap script:

```env
CUBICASA_R2_REMOTE=r2
CUBICASA_R2_BUCKET=floorplan2-assets-mvp
CUBICASA_R2_KEY=datasets/cubicasa5k/raw/cubicasa5k.zip
```

For app artifacts in staging/production, the same R2 account can be used with
the app's existing S3-compatible settings:

```env
STORAGE_PROVIDER=s3
S3_ENDPOINT_URL=https://<ACCOUNT_ID>.r2.cloudflarestorage.com
S3_REGION=auto
S3_BUCKET=floorplan2-assets-mvp
S3_ACCESS_KEY_ID=<secret>
S3_SECRET_ACCESS_KEY=<secret>
S3_FORCE_PATH_STYLE=true
```

## Verification

Host filesystem:

```bash
find /opt/floorplan2/api-data/cubicasa5k/cubicasa5k -maxdepth 5 -name model.svg | head
```

Container filesystem:

```bash
docker compose --env-file .env.cloud -f docker-compose.cloud.yml exec api \
  python -c 'from app.config import get_settings; s=get_settings(); root=s.resolved_cubicasa_data_root; print(root); print("exists:", root.is_dir()); print("sample:", next(root.glob("*/*/model.svg"), None))'
```

API smoke:

```bash
scripts/smoke_cloud.sh --env-file .env.cloud
```

## Rollback

If CubiCasa causes operational issues:

1. Keep the R2 object intact.
2. Stop the API.
3. Move or rename the extracted host folder.
4. Restart the API; CubiCasa endpoints will return unavailable, while the rest
   of the app can still run.

## License note

CubiCasa5K is licensed as CC BY-NC 4.0. For a paid/customer-facing production
launch, validate the commercial/license implications before relying on it as a
production catalog.
