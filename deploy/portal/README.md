# Medivo patient demo on Render

Use this directory's Dockerfile with build context at the repository root, a **Free** Docker web service, one instance and health path `/healthz`. The service uses Render's own HTTPS URL and PORT. No carrier secrets, external database or paid AI APIs are required. The separate voice gateway and its Blueprint have their own data and deployment.

Open `/` to start as Meera. Use the account menu to switch to Arjun (swap partner) or Riya (empty calendar). Each browser's demo has its own temporary Postgres schema, limited to 48 active demos per instance. Only use fictional details. All data resets on process restart or free-service sleep. An idle browser clinic expires after two hours. No operator console or live SMS delivery is exposed. The owner can simulate a due reminder, and share a pickup URL and separate helper PIN once.

- `/phone` uses the patient's calendar for the keypad simulation.
- `/line` rehearses inbound verification with demo credentials.
- `/pickup` reads a pass ID from the URL fragment. The PIN is sent separately.

## Speech on the free instance

Build with Vite mode `portal` and the Dockerfile here. Model weights are downloaded and verified at image build time. No client model, WASM runtime, paid API or API key is required.

The default microphone and file upload use the same authenticated route. Medivo processes up to 25 seconds of normalized mono PCM in memory. The native CPU recognizer skips long quiet edges, keeps internal pauses, sizes its buffers to the recording and reuses the language detection pass. Each request has its own process. Recognition and Piper playback share a lock so that the two models never reside in memory together. Only submitted text enters the visit workflow. Review dates, times and the visit type before sending.

Optional **Live dictation** appears in browsers with a speech provider. Select English, Hindi or Hinglish and enable it only if comfortable with the browser provider potentially receiving audio. From Auto, the switch starts in the UI language. English uses en-IN. Hindi and Hinglish use hi-IN. It shows interim words, preserves the previous draft on failure and never silently uploads a failed browser recording. Files always use Medivo's server. Do not use real patient details.

For replies, Medivo prefers an installed voice marked local by the browser, prioritizing Indian English and Hindi. The server verifies the signed-in patient and current task before returning playback text. If no matching voice is installed or playback cannot start, the server generates the audio. The playback path never selects a remote browser voice. On the free CPU, server recognition and audio generation can take tens of seconds, especially after an idle period.

## Checks

Run `python -m pytest tests/test_public_portal.py` for authentication, consent and transcription safeguards. To exercise the actual deployment with Chromium, set `PORTAL_URL` to its HTTPS origin and run `node tests/portal-speech-browser.mjs`. The suite plays a synthetic English phrase through a virtual microphone, uploads synthetic Hindi and Hinglish recordings, checks intents and spoken replies, and fails on attempted model downloads. Simulated browser voices and dictation events verify local voice selection, playback fallback, language choice, partial results, cancellation and error handling. A device with a working provider is needed to assess that provider's recognition accuracy.

For the local desktop app use the root instructions. Its regular sign-in and offline recognition are unchanged. The separate Exotel service does not use this image.
