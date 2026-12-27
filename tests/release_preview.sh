#!/usr/bin/env bash
# Only accepts the intercepted loopback preview fixtures in preview-browser.mjs.
set -euo pipefail
mkdir -p .release
exec 9>.release/browser.lock
flock -n 9 || { echo "Another browser test is using the test database"; exit 2; }
if curl -s --max-time 2 http://127.0.0.1:3101/healthz >/dev/null; then echo "Port 3101 in use";exit 2;fi
mkdir -p .test-browser .release
.venv/bin/python -m server --test-db --reset-demo
printf '%s\n' 'demo--3101--preview.chatgpt.site' > .test-browser/private-patient-demo
cp .test-browser/private-patient-demo .test-browser/private-meera-demo
CODEX_PREVIEW_HOST=demo--3101--preview.chatgpt.site MEDIVO_COLD=1 .venv/bin/python -m server --test-db --port 3101 >.release/preview-server.log 2>&1 &
pid=$!
function stop_preview_fixture(){
  kill -TERM "$pid" 2>/dev/null || true
  wait "$pid" || true
  .venv/bin/python -c 'from pathlib import Path
for p in ("private-meera-demo","private-patient-demo"):
 (Path(".test-browser")/p).unlink(missing_ok=True)'
}
trap stop_preview_fixture EXIT
for i in $(seq 1 80);do
 if curl -sf http://127.0.0.1:3101/healthz >/dev/null; then break; fi
 kill -0 "$pid";sleep 1
done
node tests/preview-browser.mjs
