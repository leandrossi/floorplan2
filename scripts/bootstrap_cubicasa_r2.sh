#!/usr/bin/env bash
set -euo pipefail

REMOTE="${CUBICASA_R2_REMOTE:-r2}"
BUCKET="${CUBICASA_R2_BUCKET:-floorplan2-assets-mvp}"
KEY="${CUBICASA_R2_KEY:-datasets/cubicasa5k/raw/cubicasa5k.zip}"
BOOTSTRAP_ROOT="${CUBICASA_BOOTSTRAP_ROOT:-/data/cubicasa5k}"
DATA_ROOT="${CUBICASA_DATA_ROOT:-${BOOTSTRAP_ROOT}/cubicasa5k}"
ARCHIVE_PATH="${CUBICASA_ARCHIVE_PATH:-${BOOTSTRAP_ROOT}/cubicasa5k.zip}"
FORCE="${CUBICASA_FORCE_BOOTSTRAP:-0}"
KEEP_ARCHIVE="${CUBICASA_KEEP_ARCHIVE:-0}"

usage() {
  cat <<'EOF'
Usage: scripts/bootstrap_cubicasa_r2.sh

Downloads the CubiCasa5K ZIP from Cloudflare R2 with rclone and extracts it
to the filesystem path used by the API.

Environment variables:
  CUBICASA_R2_REMOTE          rclone remote name (default: r2)
  CUBICASA_R2_BUCKET          R2 bucket (default: floorplan2-assets-mvp)
  CUBICASA_R2_KEY             ZIP object key (default: datasets/cubicasa5k/raw/cubicasa5k.zip)
  CUBICASA_BOOTSTRAP_ROOT     Host/container extraction root (default: /data/cubicasa5k)
  CUBICASA_DATA_ROOT          Expected extracted dataset root (default: $CUBICASA_BOOTSTRAP_ROOT/cubicasa5k)
  CUBICASA_ARCHIVE_PATH       Temporary ZIP destination (default: $CUBICASA_BOOTSTRAP_ROOT/cubicasa5k.zip)
  CUBICASA_FORCE_BOOTSTRAP    Set to 1 to re-download/re-extract even if data exists
  CUBICASA_KEEP_ARCHIVE       Set to 1 to keep the ZIP after extraction

Example:
  CUBICASA_BOOTSTRAP_ROOT=.data/cubicasa5k scripts/bootstrap_cubicasa_r2.sh
EOF
}

if [[ "${1:-}" == "-h" || "${1:-}" == "--help" ]]; then
  usage
  exit 0
fi

require_command() {
  if ! command -v "$1" >/dev/null 2>&1; then
    echo "Missing required command: $1" >&2
    exit 1
  fi
}

has_dataset() {
  [[ -d "$DATA_ROOT" ]] && find "$DATA_ROOT" -maxdepth 5 -type f -name model.svg -print -quit | grep -q .
}

require_command rclone
require_command unzip
require_command find

if has_dataset && [[ "$FORCE" != "1" ]]; then
  echo "CubiCasa dataset already available at: $DATA_ROOT"
  echo "Set CUBICASA_FORCE_BOOTSTRAP=1 to refresh it."
  exit 0
fi

mkdir -p "$BOOTSTRAP_ROOT"

echo "Downloading CubiCasa ZIP from ${REMOTE}:${BUCKET}/${KEY}"
rclone copyto "${REMOTE}:${BUCKET}/${KEY}" "$ARCHIVE_PATH" --progress

if [[ ! -s "$ARCHIVE_PATH" ]]; then
  echo "Downloaded archive is missing or empty: $ARCHIVE_PATH" >&2
  exit 1
fi

echo "Extracting $ARCHIVE_PATH into $BOOTSTRAP_ROOT"
unzip -oq "$ARCHIVE_PATH" -d "$BOOTSTRAP_ROOT"

if ! has_dataset; then
  echo "CubiCasa extraction finished, but no model.svg files were found under: $DATA_ROOT" >&2
  echo "Check whether CUBICASA_DATA_ROOT should point to a different extracted directory." >&2
  exit 1
fi

if [[ "$KEEP_ARCHIVE" != "1" ]]; then
  rm -f "$ARCHIVE_PATH"
  echo "Removed temporary archive to save disk: $ARCHIVE_PATH"
fi

echo "CubiCasa dataset ready at: $DATA_ROOT"
