#!/usr/bin/env bash
# Recreates ONLY the separate .rehearsal database. The main preview is untouched.
set -euo pipefail
export HF_HUB_OFFLINE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
mkdir -p .release evidence
if curl --max-time 3 -s http://127.0.0.1:3118/healthz >/dev/null;then echo "Stop the local rehearsal on 3118 first.";exit 2;fi
for mode in ${*:-success refusal delay repeat};do
 case "$mode" in success|refusal|delay|repeat|clocks) ;; *) exit 2;; esac
 echo "Starting $mode"
 .venv/bin/python -m server --rehearsal --reset-demo
 MEDIVO_COLD=1 .venv/bin/python -m server --rehearsal --port 3118 > .release/serve-"$mode".log 2>&1 &
 pid=$!
 function stop_rehearsal(){ kill -TERM "$pid" 2>/dev/null || true; wait "$pid" || true; }
 trap stop_rehearsal EXIT
 for i in $(seq 1 90);do
 if curl -fsS --max-time 5 http://127.0.0.1:3118/healthz >/dev/null 2>&1;then break;fi
 kill -0 "$pid"; sleep 1
 done
 if [ "$mode" = clocks ]; then
  node tests/voice-times.mjs
  stop_rehearsal
  trap - EXIT
  continue
 fi
 node tests/release-story.mjs "$mode"
 stop_rehearsal
 trap - EXIT
 .venv/bin/python -m tests.release_ledger "$mode"
done
