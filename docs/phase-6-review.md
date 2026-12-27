# Medivo · Phase 6 review

**Code Crude · 27 December 2026**
[Try the demo](../RUN.md#resume-a-call) · [Requirements](phases/06-recovery.md) · [Progress](../PROGRESS.md)

## What changed

A lost reply can leave the patient unsure whether an appointment moved. Medivo now hides the visit, stops audio and requires a fresh sign-in. It checks the saved result before speaking again. The patient can then repeat the appointment time by microphone, upload or keyboard. A clock and a written date show what the clinic has on file.

The interruption button reproduces a pause. The browser test goes further. It deliberately discards the successful network response **after** both patients approve a swap, then inspects both calendars. Meera’s review moves from 12:15 PM to 10:45 AM. Arjun gets 12:15 PM. Meera’s 9:30 AM scan stays where it was. Each history records one exchange.

[Locked call](../evidence/phase6-locked.png) · [Sign-in](../evidence/phase6-signin.png) · [Recovered visit](../evidence/phase6-resumed.png) · [Hindi correction](../evidence/phase6-correction.png) · [Time confirmed](../evidence/phase6-matched.png)

## Acceptance

| Check | Observed result |
|---|---|
| C1 · Interrupted work | Before approval, Medivo checks whether the offer still applies. Expired offers require fresh consent. While waiting, one approval cannot move either visit. After a commit, a new app and database process recovered one verified booking. |
| C2 · Current time | The server checks the visit, revision, date and start time. A clinic edit invalidates a stale response. Ambiguous times prompt for clarification. Duplicate and concurrent responses cannot spend another attempt. |
| R08 · Lost confirmation | A dropped swap response followed by fresh sign-in produced one exchange and two verified replacement records. The [redacted trace](../evidence/phase6-recovery.json) includes the subsequent two time answers. |
| R09 · Failed return | An incorrect code exposed no visit or patient name and started no speech. A different patient and a session issued before the interruption could not resume the task. |
| R10 · Two mistakes | The first mismatch prompted a correction. Two wrong answers opened a staff case with the last verified time. No visit moved. Two visits for one person can be reviewed independently. |

## Speech checks

| Session | Old time | Correct time | Result |
|---|---|---|---|
| English | Quarter past twelve in the afternoon | Ten forty five in the morning | Corrected, then confirmed |
| हिन्दी | सवा बारह | पौने ग्यारह | सुधार के बाद समय सही मिला |
| Hinglish | मेरा रिव्यू दोपहर सवा बारह बजे है | मेरी अपॉइंटमेंट सुबह पौने ग्यारह बजे है | Corrected, then confirmed |

Recognition used faster-whisper small with CPU INT8 inference. Piper synthesized the replies locally. For each language, the test authenticated both patients, saved the exchange, interrupted the session, rejected an incorrect login code and recovered using a valid new code. Each selected WAV went through local speech recognition. The test submitted its unedited caption and checked the database. All six selected inputs reached the expected state. Nine spoken replies were generated and checked for duration and signal, including the initial readback, correction and confirmation.

**Recognition limits.** The two short Hindi samples triggered low-confidence warnings. Examples included “सवा बारा” and “पुने ग्यार”. Variants are interpreted within time checks only. Some additional exploratory clips produced incomplete or incorrect words, including longer Hindi expressions for minutes. Review the editable caption before pressing **Send**. Use the keyboard if the audio is unclear. These selected synthetic clips do not establish performance with live speakers, accents, background noise or phone networks.

[Audio results and transcripts](../evidence/phase6-audio.json) · [Fixture guide](../tests/fixtures/README.md) · [Audio test](../tests/recovery_audio.py)

## Microphone path

The English recording flowed through Chromium’s microphone, editable caption and Send button after the lost swap reply. In the [first short Hindi microphone trial](../evidence/phase6-short-utterance.json), the caption for “सवा बारह” lost its last sound and read “सवा बार”. The test expected a correction. Medivo requested clarification because the hour was incomplete. That was a safe fallback and fell short of recognizing this short utterance on the first try. The next run recognized the fuller Hindi sentence. The Hinglish transcript contained “पने गारा” for “पौने ग्यारह”, so it prompted for clarification too. Medivo now recognizes this sound variation as a pair of words in a time check. A partial or conflicting phrase still requires clarification. [Parser checks](../evidence/phase6-recognition.txt) cover both recorded captions. The retest used a fuller Hindi sentence for the old time and a Hinglish reply for the correct time after fresh sign-in. The browser played both responses. Those trials used Chromium’s virtual microphone. No human voice was recorded. [Hindi and Hinglish browser measurements](../evidence/phase6-microphone.json) · [Test code](../tests/recovery-mic.mjs)

## Verification record

- **Server** · 221 passed in the complete regression run, 10 passed in the language run, 52 passed in the focused run and 39 passed in the final speech parser run. There were **236 distinct test cases** across all runs. The [full run](../evidence/phase6-backend.txt), [language cases](../evidence/phase6-language.txt) and [final focused checks](../evidence/phase6-staff.txt) overlap. The final group covers the per-visit staff case fix, migration, rejection paths and earlier appointment checks.
- **Browser** · **14 checks passed**, including the three automated accessibility scans. Chromium used the production build, isolated PostgreSQL, a WAV-backed virtual microphone and a separate patient session. The test checked audio playback, the caption and send flow, repeat sign-in, recovery after going offline while recording, and staff resolution. Automated accessibility scans found no violations on the three scanned views. Layout checks covered widths of 320, 360, 390, 768, 1024 and 1366 pixels. [Browser results](../evidence/phase6-browser.json)
- **Review** · The desktop return button initially stretched to fill the appointment panel. It now has a compact height checked by the browser test. An earlier staff queue grouped two mismatched visits under one patient. Each visit now retains its own case and history state.
- **Build and preview** · Ruff, TypeScript and the production build passed. The [preview service check](../evidence/phase6-preview.txt) used the configured host and secure cookies and compared schedules before and after sign-in. Demo PINs are supplied separately.

[Hindi mobile visit](../evidence/phase6-hindi-mobile.png) · [Handoff](../evidence/phase6-staff.png) · [Review queue](../evidence/phase6-queue.png) · [Patient history](../evidence/phase6-history.png)

## Reproduce the checks

Follow [local setup and isolation](../RUN.md#rebuild-or-verify). From the application folder, run these checks in sequence. Use the two isolated server commands in RUN.md before each browser script, resetting only the test database. Allow the models to warm up.

~~~sh
npm run build
.venv/bin/ruff check server tests
MEDIVO_COLD=1 .venv/bin/python -m pytest -v tests
MEDIVO_COLD=1 .venv/bin/python -m tests.recovery_audio
CHROMIUM_PATH=/usr/bin/chromium npm run test:recovery
# Stop the test server, reset the isolated browser data and restart the test server.
CHROMIUM_PATH=/usr/bin/chromium node tests/recovery-mic.mjs
~~~

The current complete suite includes the 15 new cases added during verification. The earlier full run covered 221 of them. All 15 additions passed in the focused runs.

## Boundaries

Use fictional data only. This is a browser voice assistant with a local test inbox. No telephone callback, SMS, real clinic connection or staffed support service is enabled. Recovery requires the same browser profile, an eligible active request and a fresh login within the 30-minute window. On a fully offline device the screen locks immediately. The server can revoke its session only once it receives a request. Unsent recordings are discarded. Staff resolution remains distinct from the patient repeating the correct time. Manual listening and a physical-device trial remain open.

At the end of Phase 6, no reminder or pickup permission was requested. See [Phase 7](phase-7-review.md) for the subsequent implementation.
