# Medivo · Appointments

[Run the demo](../RUN.md) · [Scope](phases/04-booking.md) · [Acceptance tests](acceptance.md) · [Progress](../PROGRESS.md)

## Try it as Riya

Sign in as Riya Singh using the private test inbox. Open **Talk to Medivo**, speak a request and stop. Check the caption and press **Send**. Listen to the read-back or check the visit card. Say “confirm”, “हाँ” or “haan confirm kar do” and send that second turn, or use the button. Change the proposed time or decline whenever needed.

| Try saying | What to check |
|---|---|
| “Kal subah eye scan book kar do.” | A morning [offer](../evidence/phase4-booking.png) appears. The calendar stays empty until approval. The [receipt](../evidence/phase4-booked.png) shows a verified visit. |
| “मेरे स्कैन का समय कल दोपहर में बदल दीजिए।” | The [Hindi view](../evidence/phase4-reschedule-hindi.png) shows the old and proposed times together. The original remains confirmed until you approve the new time. |
| “Cancel my scan.” | Check the exact visit in the [cancellation view](../evidence/phase4-cancellation.png). Keep it or confirm cancellation. The appointment remains in [history](../evidence/phase4-activity.png). |

The [dashboard](../evidence/phase4-dashboard.png) also supports a button-only path. Choose a service and date, open the [time picker](../evidence/phase4-time-picker.png), or [manage a visit](../evidence/phase4-manage.png). All dates use Indian Standard Time. The demo uses a fictional 30-day calendar, the four services from Phase 3, and three patient accounts. Only the patient who owns a visit can change it.

## Evidence

| Gate | Result and evidence |
|---|---|
| B1 · Consent | A proposal is valid for five minutes. A different patient, stale version, expired offer or conflicting action cannot use the approval. Multiple visits require a selection. Declining or asking for a correction makes no write. |
| B2 · Reliability | The two-patient race allows one winner. Replayed confirmations cannot create duplicate visits. The browser test drops a response after the server commits, reconnects and reloads. A separate injected mismatch leaves verification pending. An interrupted reschedule rolls back the change. |
| B3 · Replanning | The clinic checks fresh availability under a transaction lock, including the old visit, candidate, service, gap and clinician. A withdrawn slot revokes consent. [Before and after with approval events](../evidence/phase4-replan.json) |
| R11 · Delay | A 30-minute clinic delay rules out the 11:00 am review. The old scan and review survive, with a travel case for demo staff. [Travel window](../evidence/phase4-travel.png) |

### Meera’s noon bus

Her 9:30 am eye scan ends at 10:00. A 15-minute gap makes 10:15 the earliest review. A 15-minute ride and 10 minutes for boarding mean she needs to leave by 11:35. A 30-minute review must start by **11:05** with no clinic delay.

| Calendar state | Confirmed review | Candidate | Spare time |
|---|---|---|---|
| Before approval | 12:15 pm | 11:00 am | 5 minutes |
| 11:00 withdrawn during recheck | 12:15 pm | 10:30 am on the isolated backup calendar | 35 minutes |
| Second approval and independent status read | 10:30 am | Saved | 35 minutes |
| Separate run with 30-minute delay | 12:15 pm | No suitable slot, staff review | Latest start 10:35 am |

These are travel estimates. The second vacancy is seeded only for the isolated test. Private appointment exchanges are outside Phase 4.

## Tests and limits

The [private preview check](../evidence/phase4-preview.txt) signed in with a one-time code, transcribed a Hinglish request, received a spoken offer, declined it, compared the calendar before and after, then signed out. It used the running server over loopback with its configured HTTPS origin. No patient appointments were altered on the preview during the check.

- **135 backend tests passed**, including 27 scheduling tests. [Backend results](../evidence/phase4-backend.txt) cover the portal, access controls, speech handling, clinic information, persistence, appointment changes, competing requests, retries, expiry, safety and travel.
- [Speech results](../evidence/phase4-audio.json) cover 18 synthetic turns. Each language completed one booking, one reschedule and one cancellation, each approved in a separate voice turn. The test checks intent, requested period, resulting calendar state and decoded reply audio. Six short confirmation captions were flagged for review. The automated test submitted these as displayed. The UI always waits for the user to send a caption.
- [12 portal checks](../evidence/browser-results.json) passed, including sign-in, keyboard navigation, separate accounts, offline recovery, privacy and layouts from 320 to 1440 pixels.
- **12 appointment browser checks passed.** [Browser results](../evidence/phase4-browser.json) cover a virtual microphone, spoken playback, file upload, mobile Hindi, Hinglish cancellation, touch controls, a dropped response, reload and accessibility scans. Automated checks cannot establish full accessibility.
- Speech uses local faster-whisper small INT8, with Piper Lessac for English and Priyamvada for Hindi and Hinglish. The fixed test inputs use Lessac and Rohan. They are selected samples. Earlier phrasings were misheard, including “please book” and an afternoon change. One virtual microphone trial misheard the service in “eye scan” and did not propose a visit. The recordings exercise specific supported paths. A physical microphone, varied accents and noisy environments still need human trials.
- The app uses PostgreSQL and a local calendar. It sends no SMS and makes no appointments with a real provider. Keep sign-in PINs private. Use only fictional data. Source delivery excludes credentials, runtime records, model weights and installed dependencies. The local setup guide covers the downloads.

## What failed during testing

The first run lost the bus margin on a receipt and treated “afternoon instead” as a new request. Both have regression tests. Two early tests also tried to schedule a scan after its same-day review. The rejection was correct. The rollback and expiry tests now use a valid morning move, with a separate check for the invalid order.

A browser reload assertion ran before the visit appeared. The test now waits for it. Screen readers had a different label from the displayed time options. The buttons now use the visible text and add clinician details separately. Re-encoding a 16 kHz recording in the browser garbled a Hindi confirmation. Compatible PCM WAV files now bypass re-encoding and a browser assertion compares the transmitted bytes. A separate language test distinguishes “बदल दो” from “दो बजे”.

During concurrent testing one playback exceeded the browser timeout and a request for a step trace did not return the expected list. The suites were rerun separately. A slow first request is possible while the local models load. If audio fails, the displayed proposal and manual controls remain available. Never confirm an incorrect caption.

[Commands and isolated failure controls](../RUN.md) · [Voice trial](voice-trial.md)
