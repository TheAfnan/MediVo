# Medivo patient demo on Render

Use this directory's Dockerfile with build context at the repository root, a **Free** Docker web service, one instance and health path `/healthz`. The service uses Render's own HTTPS URL and PORT. No carrier secrets, external database or paid AI APIs are required. The separate voice gateway and its Blueprint have their own data and deployment.

Open `/` to start as Meera. Use the account menu to switch to Arjun (swap partner) or Riya (empty calendar). Each browser's demo has its own temporary Postgres schema, limited to 48 active demos per instance. Only use fictional details. All data resets on process restart or free-service sleep. An idle browser clinic expires after two hours. No operator console or live SMS delivery is exposed. The owner can simulate a due reminder, and share a pickup URL and separate helper PIN once.

- `/phone` uses the patient's calendar for the keypad simulation.
- `/line` rehearses inbound verification with demo credentials.
- `/pickup` reads a pass ID from the URL fragment. The PIN is sent separately.

The production build here uses Vite mode `portal`. The multilingual Whisper small ONNX model (onnx-community, OpenAI Whisper, MIT) is checked at build time against `whisper.sha256`. Transformers.js and ONNX Runtime Web process audio on the device, including uploads. Allow roughly 275 MB on first use and enough browser memory for inference. A modern Chrome browser on a laptop is recommended. Speech recognition is fallible. Review the transcript before sending it. The server receives only submitted text and uses the existing Piper voices for replies. See the repository's voice licenses for attribution and usage restrictions.

Validate the isolation and consent paths with `python -m pytest tests/test_public_portal.py`. For the regular local app use the root instructions. Its normal sign-in and speech processing are unchanged.
