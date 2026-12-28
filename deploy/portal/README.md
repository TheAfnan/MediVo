# Medivo patient demo on Render

Use this directory's Dockerfile with build context at the repository root, a **Free** Docker web service, one instance and health path `/healthz`. The service uses Render's own HTTPS URL and PORT. No carrier secrets, external database or paid AI APIs are required. The separate voice gateway and its Blueprint have their own data and deployment.

Open `/` to start as Meera. Use the account menu to switch to Arjun (swap partner) or Riya (empty calendar). Each browser's demo has its own temporary Postgres schema, limited to 48 active demos per instance. Only use fictional details. All data resets on process restart or free-service sleep. An idle browser clinic expires after two hours. No operator console or live SMS delivery is exposed. The owner can simulate a due reminder, and share a pickup URL and separate helper PIN once.

- Old `/phone` and `/line` links return to the dashboard. The patient site excludes the simulator and its API. The separate [incoming call service](../../docs/phases/09b-india.md) handles real keypad calls once a phone number is connected.
- `/pickup` reads a pass ID from the URL fragment. The PIN is sent separately.

## Speech on the free instance

Build with Vite mode `portal` and the Dockerfile here. Model weights are downloaded and verified at image build time. No client model, WASM runtime, paid API or API key is required.

**Live dictation** starts enabled when the browser supports speech recognition. Nothing listens until you tap the microphone. Select English, Hindi or Hinglish before speaking. English follows the browser's English locale (India, United States, United Kingdom, Australia or Canada) and defaults to en-IN otherwise. Hindi and Hinglish use hi-IN. The browser may send microphone audio to its speech provider. Use fictional demo data. To opt out, clear the Live dictation checkbox or choose Auto. Medivo remembers this preference in the browser.

### Hands-free calls

In **Talk to Medivo**, select a speech language, leave spoken replies and **Live dictation** on, and tap **Start hands-free call** once. Allow microphone access. Wait for **Listening** each turn. The browser releases the microphone before Medivo speaks. A new listening turn starts after playback ends, including after a clarification, confirmation question or time check.

| What to do | English | हिन्दी | Hinglish |
| --- | --- | --- | --- |
| Confirm the offer just read out | Yes, confirm | हाँ, पुष्टि करें | Haan, confirm kar do |
| Hear the last reply again | Repeat that | दोबारा बोलो | Dobara bolo |
| Change the subject | New request | नया सवाल | Naya sawaal |
| Finish | End call | कॉल बंद करो | Call band karo |

Say “Switch to Hindi”, “English mein bolo” or “हिंग्लिश में बोलो” to switch the listening language. **End call** turns off voice and leaves the current request on screen. **Pause call** signs the patient out for private recovery. Backgrounding the tab, a permission error, failed audio, a staff handoff or about a minute of silence stops continuous listening. Resuming requires another tap.

The app submits only final transcripts. A decision requires a separate spoken response bound to that task and offer. Silence and partial words never approve an offer. A low-confidence decision triggers another read-back. The server rejects stale turns and prevents automatic first questions from answering another tab's offer. For manual editing, check **Review before sending**. Manual dictation, muted replies, and an existing unsent message keep the Send button. A failed browser recording is never silently uploaded.

Files and standard recordings use the authenticated Medivo service, which handles up to 25 seconds of mono PCM in memory. Server transcription can take tens of seconds on the free CPU. Browser dictation skips that process. The fallback recognizer skips long quiet edges, keeps internal pauses and reuses the language detection pass.

**Medivo voice** is the default. English uses Piper Lessac. Hindi and Hinglish use Piper Priyamvada. The server reads dates, clock times and room numbers aloud in words, keeping the exact caption visible. The portal checks the signed-in patient, task version and swap offer before and after generating audio. It assembles common replies from the public voice library in memory. Unfamiliar sentences use the same voice in an isolated process and can take longer on free CPU. No reply text is sent to an external TTS provider. A matching installed local voice, when available, is an optional setting under **Reply voice**.

### Rebuilding the voice library

From the repository root with the pinned Python dependencies installed, run the following commands on a development machine.

```sh
python -m server.download_models --prompts-only
OPENBLAS_NUM_THREADS=1 python -m deploy.portal.render_voices
python -m pytest -q tests/test_narration.py
```

The generator enumerates fixed public templates, fictional clinic listings, individual digits, calendar dates and common times. It never queries the database or reads recordings. Only the server image contains the compressed clips in `server/voices/`. Each request returns just the authorised WAV. When a template changes the generator reuses exact matches and removes obsolete clips. After changing model versions or tuning, add `--rebuild`. Review the [voice credits and terms](../../licenses/README.md) before distribution.

## Checks

Run `python -m pytest tests/test_public_portal.py` for authentication, consent and transcription safeguards. To exercise the actual deployment with Chromium, set `PORTAL_URL` to its HTTPS origin and run `node tests/portal-speech-browser.mjs`. The suite plays a synthetic English phrase through a virtual microphone, uploads synthetic Hindi and Hinglish recordings, checks intents and spoken replies, and fails on attempted model downloads. Simulated browser voices and dictation events verify local voice selection, playback fallback, language choice, partial results, cancellation and error handling. A device with a working provider is needed to assess that provider's recognition accuracy.

For speed checks on the warmed portal, set `TEST_PART=fast` and `ROUNDS=3` when running the browser suite. It injects a final recognition event and times DOM updates and playback of actual server audio through Web Audio. These measurements exclude microphone capture, provider recognition and hardware output delay. They are not an end-to-end latency guarantee.

For continuous calls, set `TEST_PART=call` or `TEST_PART=swap` in the browser suite. These tests simulate recognition events against the real portal. The separate `node tests/call-mic.mjs` check uses Chrome's active speech provider with synthetic WAV input, one initial mic tap, and accelerated playback of the portal's actual spoken replies. It follows the clarification and confirmation branches for the demo reminder, then checks that tracks stop. Use the same environment variables as the next check.

To time speech recognition too, set `CHROMIUM_PATH` to a desktop Google Chrome executable (135 or newer) with a working speech provider and run `node tests/live-mic.mjs` with the same `PORTAL_URL`. Chrome sends synthetic speech to its provider using a virtual microphone. The test measures from the last block of speech above the noise threshold to request dispatch, visible reply and Web Audio playback. It also verifies intent, service and track release. Speaker and network conditions can change the results. This measures synthetic utterances, not accuracy for real callers.

For the local desktop app use the root instructions. Its regular sign-in and offline recognition are unchanged. The separate Exotel service does not use this image.
