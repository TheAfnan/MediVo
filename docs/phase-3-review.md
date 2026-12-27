# Medivo · Phase 3 review

**Code Crude** · 27 December 2026 · Ready for review

[Sign in and try it](../RUN.md) · [Phase scope](phases/03-agents.md) · [Approvals](../PROGRESS.md)

## Try three requests

Sign in as **Meera Sharma**, open **Talk to Medivo** and leave the language on **Auto**. Tap the microphone, speak, stop and check the caption before sending. Use **New request** between examples to start fresh.

| Say | Expected answer |
|---|---|
| “Where is the eye clinic?” | Jaipur Eye Clinic in Malviya Nagar. Ask for Dr. Patel and choose Nisha or Neha. |
| “आँखों के स्कैन के लिए क्या लेकर आऊँ?” | डेस्क 2 पर जाएँ, फिर कमरा 2 में जाएँ। बुकिंग की पर्ची साथ लाएँ। |
| “Eye scan kahan hoga, aur kya laana hai?” | Spoken Hinglish directions. The guide shows Desk 2 → Room 2, a booking slip and the matching 9:30 am scan. |

The eye review has a different room and time. Try **Eye review** to see Desk 2 → Room 5 and the 12:15 pm appointment. A dental checkup uses a second clinic in Bani Park. The guide separates general clinic information from an appointment in the signed-in patient’s records.

[Directory](../evidence/directory.png) · [Doctor choice](../evidence/choose-doctor.png) · [Visit guide](../evidence/visit-guide.png) · [Hindi on a phone](../evidence/guide-hindi-mobile.png) · [Hinglish](../evidence/guide-hinglish.png)

## What passed

| Check | Result | Evidence |
|---|---|---|
| Caption repetition and retry | 6 passed | [Decoder checks](../evidence/phase3-decoder.txt) |
| Server, database and restart | 101 passed | [Test names](../evidence/phase3-backend.txt) |
| Clinic workflow in Chromium | 7 passed | [Microphones, results, staff, task switching and mobile layout](../evidence/clinic-browser.json) |
| Existing assistant in Chromium | 6 passed, 1 passed after correction | [First run](../evidence/voice-browser.json) · [Hindi history rerun](../evidence/voice-browser-hi.json) |
| Existing portal in Chromium | 12 passed | [Access, accessibility scans, history, responsive layout and reconnect](../evidence/browser-results.json) |
| Recorded questions through the isolated API | 9 of 9 matched | [Captions, intent, reply and audio duration](../evidence/clinic-audio.json) |
| Same nine questions through the running preview server | 9 of 9 matched | [Per-request timings](../evidence/phase3-preview.json) |

These were automated checks. A passing result means the expected task and response were produced. Captions can differ from the recording. The six search and scan questions cover both tasks in English, Hindi and Hinglish. Three more cover provider search, visit status and review instructions. Chromium sent three of the clinic clips through its virtual microphone. The server tests sent all nine as recorded WAVs. The preview check used loopback with the configured HTTPS origin, verified secure login cookies and reply audio, compared three replays and confirmed that appointments stayed unchanged. It used the same input set as the isolated test.

**Preview performance** · Median time to transcribe was 3.6 seconds. The lookup and audio generation took a median 2.1 seconds. Total processing ranged from 3.1 to 14.5 seconds with a median of 5.2 seconds. The test excludes recording time, caption review, external network delay and playback. Local CPU contention can slow speech considerably. The final replay ran separately. An [earlier run during build activity](../evidence/phase3-preview-loaded.json) took a median 11.2 seconds and reached 26 seconds.

## What happens behind the answer

- **A1 · Routing.** LangGraph chooses read-only tools from the request, existing context and the last result. A directory question can end after one lookup. A guide also checks its source and the patient’s matching appointments. [Example steps](../evidence/steps.png) · [Trace](../evidence/clinic-trace.json)
- **A2 · Source checks.** The assistant uses a local directory and versioned instructions. A missing, expired, conflicting or unapproved guide goes to staff. A failed directory lookup retries once. The isolated test controls are in [RUN.md](../RUN.md). [Expired guide](../evidence/clinic-expired.json) · [Directory outage](../evidence/clinic-outage.json)
- **A3 · Continuity.** Encrypted checkpoints keep requests and patients separate across refresh and server restart. **Recent requests** reopens a task within 30 minutes of activity. **View steps** shows tool outcomes without exposing the full conversation. [Saved requests](../evidence/recent-requests.png)
- **H1 · Staff review.** A demo operator can claim and resolve administrative questions. The patient receives updates automatically. Clinical and emergency cases only allow acknowledgement. [Staff view](../evidence/worklist.png)

## Evidence limits and fixes

Speech recognition uses faster-whisper with Whisper small on CPU in INT8 mode. Piper voices are Lessac for English and Priyamvada for Hindi and Hinglish. Synthetic input voices were Lessac and Rohan. [Speech terms](../licenses/README.md) · [Test recordings](../tests/fixtures/README.md)

Early runs misheard Hindi words for eyes and visits and the Hinglish phrase “eye clinic.” The matcher now recognises those variants. The transcript can still contain mistakes, so every caption is editable. The isolated API run predates a small wording change. The latest nine preview audio tests included the handling of partial words and repetition. The running preview and final browser checks used the updated speech. Concurrent test resets interfered with a rate-limit check. The full suite passed after separating runs. An early server startup under load exceeded the launch window, so planner startup now runs in the background.

All clinics, providers, instructions and visits are fictional fixtures. Search covers the supplied directory and supported phrasing. It does not establish live availability. The [human voice trial](voice-trial.md), accent coverage, noisy-room tests with real speakers, physical phone microphones and pronunciation review remain open. This demo makes no real bookings, gives no clinical advice and has no staffed emergency service.

An [earlier microphone check](../evidence/voice-retry-initial.json) heard “बा” at the start of a Hinglish request for a review before twelve. The assistant recognised the rescheduling intent and requested the missing time. The check expected a noon clarification and failed. Medivo now prepares its recording processor before opening the microphone to reduce the risk of losing initial words. The same unmodified clip and assertion were used for the rerun. [Separate checks](../evidence/clarification-checks.json) confirm that the truncated phrase still prompts for a time, while “बारह”, “12” and “twelve” prompt for noon confirmation.

A [second trial](../evidence/voice-retry-second.json) produced the longer fragment “बार से पहले”. The assistant now asks about noon for that phrasing only at the beginning of an untimed scheduling request. It holds a suggestion for confirmation. It never stores a deadline on that turn. A different [Hindi microphone trial](../evidence/clinic-retry-initial.json) returned a location without the guide after hearing “क्या लिकर” for “क्या लेकर”. That variant and “साथ लि कर” now lead to the appropriate preparation question. Another [microphone pass](../evidence/clinic-retry-second.json) voiced the same sound as “लिगर”. The matcher accepts these vowel and consonant variations only after “क्या” or “साथ”. Five extra backend cases check these issues, a split spelling and negative examples. [Eight follow-up checks](../evidence/phase3-preview-clarifications.json) on the updated preview include these transcripts and a fresh scan and review question.

One [high-load run](../evidence/voice-load.json) produced an unintelligible transcription for the mixed-language time request while the server suite was running. The assistant flagged uncertainty and did not set a time. An overlapping test process also tried to use the same test port. That run was stopped, and checks were repeated separately. For a reliable demo, close build processes, allow microphone access in a full browser tab and check the editable caption before sending. Use **Audio file** if live capture is unreliable.

The [earlier browser recording with conferencing filters](../evidence/voice-filtered.json) sometimes lost the word for “before” in a Hinglish time request. Medivo now requests microphone audio without automatic gain adjustment, echo cancellation or noise suppression. Playback stops before capture. This reduces signal processing and may admit more background noise. Physical-device testing remains necessary.

The initial English browser assertion accepted any clinic listing. On one pass the recogniser repeated a phrase and the result showed both clinics, so that assertion was too broad. The updated test requires the eye clinic alone and its correct neighbourhood. Repeating transcripts now trigger a second decoding attempt with the original audio. A corrected caption is flagged for review. If it still repeats, the assistant asks for another recording. [Six additional decoder tests](../evidence/phase3-decoder.txt) cover detection, retry and rejection.

The last full assistant run misread “पिछली” as “पिछ्ली” and missed the history request. The intent rule now handles both Hindi spellings. [The focused suite](../evidence/phase3-intake.txt) includes the exact missed text. The same Hindi recording and checks were also run separately in Chromium. Caption errors are still possible. These results measure scripted behaviour, not an accuracy rate for real callers.

## Reproduce

Follow [setup and test instructions](../RUN.md) to install the verified speech models and prepare the isolated browser server. The 101-test server suite ran first. The final focused run passed 57 intake and speech checks, including 50 repeated cases, six decoder cases and the new Hindi history variant. The production build and Python lint passed. Ruff is an optional development tool and is installed separately. Run tests sequentially, using a single process per test database.

~~~sh
npm run build
.venv/bin/ruff check server tests
.venv/bin/python -m pytest -v tests
.venv/bin/python -m tests.clinic_audio
node tests/clinic-browser.mjs
node tests/browser.mjs
node tests/voice-browser.mjs
MEDIVO_TEST_LANGUAGE=hi node tests/voice-browser.mjs
.venv/bin/python -m pytest -v tests/test_intake.py tests/test_decoder.py
~~~

**Phase 4 is awaiting approval.** Scheduling requests remain drafts.
