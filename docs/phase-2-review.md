# Medivo · Phase 2 voice review

**Code Crude**  ·  27 December 2026  ·  [How to run](../RUN.md)  ·  [Approval log](../PROGRESS.md)

## What works

Sign in with a fictional patient account, open **Talk to Medivo** and say “बारह से पहले रिव्यू चाहिए।” Stop the microphone, review the editable caption and choose **Send**. The assistant should ask about noon. Say “हाँ” or type “haan” to see **Before 12:00 PM**. A microphone icon, moving input meter, timer and stop button mark active capture. The speaker button can mute replies. You can replay or interrupt a reply.

The app supports draft requests for booking, rescheduling, clinic search, visit instructions, status, history, reminders and travel. It recognizes dates, time preferences, bus departures, deadlines and durations. A request can be corrected by speaking or typing. A draft cannot change a visit, schedule a message or fetch a clinic guide. Those actions belong to later phases.

[Desktop assistant](../evidence/assistant.png) · [Hindi phone layout](../evidence/assistant-mobile.png) · [Noon clarification](../evidence/clarification.png) · [Staff queue](../evidence/staff-queue.png)

## Evidence

| Check | Observed result |
|---|---|
| [Server and parsing](../evidence/phase2-backend.txt) | 66 passed, including five checks that distinguish showing visits from booking one. Tests also cover cross-patient isolation, expiry, simultaneous verification, restart and record integrity. |
| [Patient portal](../evidence/browser-results.json) | 12 browser checks passed, including Hindi and English layouts from 320 to 1440 pixels, keyboard access, offline recovery and automated accessibility checks. |
| [Voice interface](../evidence/voice-browser.json) | Seven scenarios passed in Chromium. The virtual microphone, automatic transcription, spoken replies, editing, recording cancellation, mute, interrupted playback, typed continuation, staff acknowledgement, microphone denial, audio upload and language override were exercised. The automated assistant accessibility scans returned no violations. |
| [Local audio replay](../evidence/voice-results.json) | 12 synthetic clips, four per language mode. All 12 matched the planned intent, selected key fields and language label. All returned audio. These are regression examples used in development, not an independent accuracy estimate. |
| [Private preview server](../evidence/preview-voice.json) | Three one-at-a-time audio submissions tested with the preview origin and secure session cookies over loopback. The recorded requests created drafts. Noon confirmation, clearing the draft and signing out left the test visits unchanged. |
| V2 and V3 | Tested a paraphrased follow-up, “पौने ग्यारह”, “सवा बारह”, noon, midnight, missing details and travel duration. Silence, deterministic noise, denied permission, malformed and oversized input and injected recognition or synthesis failures have automated coverage. |
| H1 and H2 | A clinical or mixed clinical turn stops intake. Emergency wording returns fixed guidance. Two unresolved turns open one case. Demo staff acknowledgement reaches the patient. No human clinician monitors this queue. |

### Response times

These measurements are in seconds. Recognition starts when the server receives audio. Send-to-audio includes interpretation and generation of the reply WAV. It excludes human time spent checking the caption and the time to play the file. The smaller sample ran on the warm private preview server, with one active client.

| Input | Recognition | Send to reply audio |
|---|---:|---:|
| English | 2.85 | 2.67 |
| Hindi | 7.00 | 2.60 |
| Hinglish | 5.81 | 2.08 |

The separate 12-clip run overlapped other automated tests. Recognition ranged from 1.40 to 26.69 seconds, with a median of 10.76 seconds. Initial model loading took 10.07 seconds in that run. This CPU deployment can be slow under load. Captions stay editable and typed requests do not depend on speech inference. Timings vary with hardware, recording length and contention.

## What testing found

- A Hindi command ending in “कर दो” was parsed as two o’clock. The updated parser distinguishes this verb from “दो बजे”.
- An early replay missed a Hindi eye-clinic search and the mixed-language deadline, and failed to split a joined bus time. The normalizer now handles common speech spellings and checks the role of the time.
- Chromium produced “रव्यू” for “review” on one run. The original interpretation created a new booking draft. A separate run heard “पच्टी” for “पिछली” and also drafted a booking. The corrected parser recognizes review variants and treats requests to show a list of existing visits as read-only. Both failures have regression tests. Exact transcripts still vary. Even a correctly classified request can have a wrong word in its caption.
- A preview test client initially combined two cookie headers during sign-in, losing the patient cookie. Reading the two headers separately resolved the test failure. The browser sign-in checks passed.

## How it works

- The browser requests the microphone only after a tap. Web Audio captures mono samples, resamples them to 16 kHz PCM and sends up to 25 seconds of audio to the authenticated Medivo server. The same path handles a short uploaded file. The browser can edit text or switch to typing.
- Silero detects speech. Multilingual Whisper small runs locally using faster-whisper 1.2.1, CTranslate2 4.9.5, CPU INT8. Whisper detects the base language. Rules for Devanagari, Romanized Hindi and mixed vocabulary select the reply mode. You can override it. Known appointment and safety terms drive the parser. This is a limited administrative assistant. Open-ended conversation and unfamiliar wording may need rephrasing.
- Piper 1.9.2 speaks the displayed response with Lessac in English or Priyamvada in Hindi. Hinglish uses the Hindi voice and mixed-language wording in Devanagari. The recognition and speech models run on the Medivo server. No speech API key or external inference service is involved. [Model sources and terms](../licenses/README.md)
- Incoming audio is processed in memory. The app does not save audio, transcripts or free-form clinical messages. It stores encrypted draft fields for 30 minutes. The staff queue holds the fictional ID by reference, a reason, timestamps, acknowledgement and, for an unresolved case, an encrypted previous task category if available. Open cases persist until acknowledged. Older acknowledged cases are cleaned after seven days on a later turn. A staff account can acknowledge a case only. It cannot change visits.
- Synthetic WAVs used for tests are separate from patient input. English used Lessac. Hindi and mixed recordings used Rohan. [Fixtures and provenance](../tests/fixtures/README.md)

## Remaining verification

Tests used synthetic speech, Chromium’s virtual microphone and a mobile viewport. They checked playback initiation with a decoded, nonempty audio buffer in a running browser audio context. No human listener rated pronunciation. A physical phone microphone, speaker echo, accents, noisy rooms, iOS Safari, Android hardware and the full [40-call human trial](voice-trial.md) are unverified. Use only fictional details. This demo is unsuitable for clinical decisions or emergencies.

The build remains on the existing private Cloud preview. The local Python server, PostgreSQL cluster and speech models exceed the available Sites runtime. No public Site was published.

**Phase 3 is pending approval.**
