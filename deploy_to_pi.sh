#!/usr/bin/env bash
set -euo pipefail

HOST="${1:-openclaw_pi}"
REMOTE_DIR="${2:-~/openclaw-pi-screen}"
RUN_AFTER="${3:-}"

echo "Deploying to ${HOST}:${REMOTE_DIR}"

# Note:
# - If your default key is passphrase-protected, SSH may prompt for passphrase.
# - If you want to force password auth (skip keys), add:
#   -o PubkeyAuthentication=no -o PreferredAuthentications=password

ssh "${HOST}" "mkdir -p '${REMOTE_DIR}'"

BASE_DIR="$(cd "$(dirname "$0")" && pwd)"
scp -r \
  "${BASE_DIR}/src" \
  "${BASE_DIR}/main.py" \
  "${BASE_DIR}/requirements.txt" \
  "${HOST}:${REMOTE_DIR}/"

if [[ "${RUN_AFTER}" == "--run" ]]; then
  ssh "${HOST}" "PYTHONPATH='${REMOTE_DIR}/src' python3 '${REMOTE_DIR}/main.py'"
else
  echo "Deployed. (Skip auto-run; pass --run to run remotely.)"
fi
