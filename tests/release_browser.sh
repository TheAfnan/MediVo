#!/usr/bin/env bash
# Run from the project root. Only the dedicated, disposable .test-browser
# data directory is reseeded, with no page open during an interval.
set -eu
export HF_HUB_OFFLINE=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
mkdir -p evidence .test-browser .test-p7 .release
mkdir -p .release
exec 9>.release/browser.lock
flock -n 9 || { echo "Another browser test is using the test database"; exit 2; }
if curl -s --max-time 2 http://127.0.0.1:3101/healthz >/dev/null; then echo "Port 3101 in use"; exit 2;fi
.venv/bin/python -m server --test-db --port 3101 > .release/browser-server.log 2>&1 &
pid=$!
trap 'kill -TERM "$pid" 2>/dev/null || true; wait "$pid" || true' EXIT
for i in $(seq 1 100); do
 if curl -fsS --max-time 5 http://127.0.0.1:3101/healthz >/dev/null 2>&1;then break;fi
 kill -0 "$pid";sleep 1
done
failed=0
suite="browser follow-browser exchange-browser recovery-browser schedule-browser voice-browser clinic-browser follow-mic recovery-mic exchange-mic"
for spec in ${*:-$suite}; do
 kill -0 "$pid"
 .venv/bin/python -m server --test-db --reset-demo >/dev/null
 file="$spec"
 export TEST_MIC=0
 if [ "$file" = follow-mic ]; then export TEST_MIC=1;file=follow-browser;fi
 echo "Starting $spec"
 if node "tests/$file.mjs" > ".release/$spec.log" 2>&1; then
 echo "PASS $spec"
 else
 echo "FAIL $spec"
 tail -12 ".release/$spec.log" | cut -c1-150
 failed=1
 fi
done
exit "$failed"
