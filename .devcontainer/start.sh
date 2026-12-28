#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
if [[ ${CODESPACES:-} != true ]]; then
  echo 'Use .venv/bin/python -m server --rehearsal --port 3118 for a local rehearsal.'
  exit 0
fi
mkdir -p .release
if curl -fsS --max-time 2 http://127.0.0.1:3000/healthz >/dev/null 2>&1; then
  echo "Another process is already using port 3000."
  exit 1
fi
nohup .venv/bin/python -m server --codespace-demo --port 3000 > .release/preview.log 2>&1 </dev/null &
pid=$!
for attempt in {1..90}; do
  if ! kill -0 "$pid" 2>/dev/null; then
    echo 'Preview failed. Check .release/preview.log.'
    exit 1
  fi
  if curl -fsS --max-time 2 http://127.0.0.1:3000/healthz >/dev/null 2>&1; then
    echo "Open https://${CODESPACE_NAME}-3000.app.github.dev/phone"
    exit 0
  fi
  sleep 1
done
echo 'Preview timed out. See .release/preview.log.'
exit 1
