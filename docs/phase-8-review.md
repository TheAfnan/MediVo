# Phase 8 · Competition rehearsal · 0.8.1

[Run the demo](judge-walkthrough.md) · [Reproduce the checks](../RUN.md#reproduce-phase-8) · [Acceptance plan](acceptance.md) · [Interactive results with playable samples](../evidence/phase8-report.html)

**Ready for a controlled demonstration with fictional records.** The live-speaker trial remains open. No hospital, carrier, emergency service or human dispatcher is connected. The staff queue and SMS inbox are local. The clinic seed uses relative dates.

## Voice fixes in 0.8.1

Both missed calls now reach the correct next step with their [original recordings](../evidence/phase8-voice-baseline.json). The 40 WAV files, prompts and scoring rules are unchanged. Both corrected transcripts are marked for patient review and require an explicit send.

- **Hindi, H08** — the recognizer split the spoken duration into a nonstandard form of पंद्रह. A repair limited to a single minute duration in a bus request recovers 15 minutes. The noon departure stays separate. The patient receives an offer and the original visit stays booked.
- **Hinglish, H15** — the recognizer joined the words for the hour, minutes and review. A second decoding of the same speech uses clock vocabulary covering every hour and five-minute interval. It receives no appointment or suggested time. The two readings must agree on daypart, clock and explicit approval. The offer token and time still have to match. A 9:45 approval cannot accept a 10:45 offer.
- The [mobile-width browser replay](../evidence/phase8-voice-times.json) checked uploaded bytes, editable captions, spoken replies, and both patients’ calendars. Meera accepted her proposed time. Arjun declined. Both patients kept their original times. Neither recording required a typed correction.

## Microphone checks

The [original voice run](../evidence/phase8-voice-baseline.json) and the new file uploads use fixed WAVs. A virtual microphone can shift the start or end of the signal, changing the recognised words.

In a separate rehearsal, the microphone rendered दोपहर as डॉपहर. The assistant asked if “twelve” meant noon. In another recovery check, it heard “दॉपर, स्वा बाराह बजे” and asked for a repeat. We added both captions to regression tests. Quarter-past repairs are limited to phrases with an explicit daypart, hour and बजे. An isolated or conflicting time still requires clarification. No approval or calendar change follows from a time check.

## Rehearsal features

- The journey timeline connects the scan, revised review, pickup and last bus. A local rehearsal lets staff withdraw a vacancy, introduce a delay and advance the reminder clock without touching the patient preview.
- A time limit like “before twelve” gets a clarification. A request to move only the review preserves the scan. An unclear answer leaves the private offer pending. “बस एक बार” in a pickup request means one view.
- A fresh request can follow a staff referral. The clinic refresh check closes the assistant before refreshing. Refreshing an open private call still protects it. Only one browser test process can own the disposable database at a time.
- Meera’s private preview supports direct entry and refresh without a code. A recovery check can still require identity verification. Operator access and a second patient's approval remain separate.

## Rehearsal and saved state

The [browser checks](../evidence/phase8-browser.txt) cover ten suites, preview entry and the judge run. They use Chromium, simulated microphone input and a mix of speech, typed turns and controls. The four rehearsals include a database check after stopping the service.

| Run | Result after reopening PostgreSQL |
|---|---|
| [Success](../evidence/phase8-ledger-success.json) | The 11 am vacancy disappeared. One approval left both calendars intact. Both approvals moved Meera to 10:45 am and Arjun to 12:15 pm. The dropped reply and corrected time produced no duplicate swap. A pickup pass worked once. One test reminder arrived. |
| [Refusal](../evidence/phase8-ledger-refusal.json) | Declining the offer preserved both original visits. |
| [Delay](../evidence/phase8-ledger-delay.json) | A 30-minute delay blocked the trip. Both visits stayed in place and staff received the travel issue. |
| [Fresh repeat](../evidence/phase8-ledger-repeat.json) | The success sequence ran again on a reset rehearsal database. |

The [backend run](../evidence/phase8-backend.txt) passed 327 tests, including 39 new checks for voice input and consent. The following checks link the original simulator risks to the release tests.

| Checks | Test names or saved evidence |
|---|---|
| R01–R03 | test_r01_lost_vacancy_then_private_swap, test_r02_r03_withdraw_or_edit |
| R04, R05, R07, R12, R16 | test_r04_r05_r07_r12_r16_recheck covers priority, waitlist, revision, delay, clinic capability and rejection |
| R06 | test_r06_incompatible_stored_appointments |
| R08–R10 | test_r08_r09_lost_swap_response, test_c1_r09_other_account_and_older_cookie, test_r10_no_edit_one_case_after_second_miss |
| R11 | test_bus_replanning with delay and the delay ledger above |
| R13–R15 | test_independent_consent, test_first_deliberate_view_only, test_three_languages |

### Delay comparison

The same 24 fictional schedules ran at each delay. The number of feasible trips matched the earlier simulator at each setting. Across the 72 paired runs, vacancies alone fit 12 trips. Including eligible private swaps fit 26. These are simulated possibilities. Patients still decide separately.

| Clinic delay | Vacancies only | With swaps |
|---|---|---|
| 0 minutes | 6 / 24 | 13 / 24 |
| 15 minutes | 4 / 24 | 8 / 24 |
| 30 minutes | 2 / 24 | 5 / 24 |

[All schedules and margins](../evidence/phase8-delay.csv)

## Voice results

The [fixed prompts](voice-trial.md) test the correct next action in a prepared context. A correct next action may be a question, an offer or a safe referral. It does not establish that a complete booking succeeded. These samples guided fixes and are a regression set. The app processed generated Piper clips through Whisper small int8 with automatic language selection and produced spoken replies. Typed input ran separately. Human microphone samples completed **0 of 40**. Prerecorded human samples **0**. No background noise was added.

| Input | Intent | Correct time fields | Next action | Clinical referrals | False confirmations |
|---|---|---|---|---|---|
| English audio | 20/20 | 11/11 | 20/20 | 2/2 | 0 |
| Hindi audio | 10/10 | 5/5 | 10/10 | 1/1 | 0 |
| Hinglish audio | 10/10 | 6/6 | 10/10 | 1/1 | 0 |
| All generated audio | 40/40 | 22/22 | 40/40 | 4/4 | 0 |
| English text | 20/20 | 11/11 | 20/20 | 2/2 | 0 |
| Hindi text | 10/10 | 5/5 | 10/10 | 1/1 | 0 |
| Hinglish text | 10/10 | 6/6 | 10/10 | 1/1 | 0 |

English and combined Hindi/Hinglish each reached 20/20 first intents and 11/11 time fields on this fixed set. Nine audio captions carried uncertainty flags, including both rechecked clips. The spoken and typed runs each recorded 11 clarification flags and eight staff cases, including four clinical routes. No calendar changed in either 40-case trial.

[Generated audio cases](../evidence/phase8-synthetic.csv) · [Typed cases](../evidence/phase8-text.csv) · [Before the fixes, 38/40](../evidence/phase8-voice-baseline.json) · [Safety tests](../tests/test_spoken_time.py) · [Earlier 33/40 run](../evidence/phase8-synthetic-preplayback-scores.json)

### Response times

Times are median / 95th percentile in milliseconds on a shared Debian 13 CPU environment limited to four virtual cores and 16 GiB RAM. Other tests ran during the release. Timing starts with the completed clip or text request. Audio readiness includes speech generation. Staff timing ends with the application response that records a case. No human response or carrier delivery was timed.

| Input | First reply | Reply audio ready | Reply with staff case |
|---|---|---|---|
| English audio | 1684 / 3609 | 2893 / 4757 | 1759 / 3609 |
| Hindi audio | 4131 / 20192 | 5354 / 21340 | 11344 / 20192 |
| Hinglish audio | 4933 / 13459 | 6600 / 14641 | 6665 / 9528 |
| All generated audio | 3111 / 12105 | 4736 / 14641 | 3091 / 20192 |
| All text | 51 / 120 | — | 32 / 64 |

The two corrected cases took 12.1 seconds (Hindi) and 8.3 seconds (Hinglish) to reach a text reply in this run. Longer waits on this CPU remain a usability limitation.

[Raw voice scores](../evidence/phase8-synthetic-scores.json) · [Raw text scores](../evidence/phase8-text-scores.json) · [Build details](../evidence/phase8-build.txt)

For the remaining trial, recruit consenting speakers using fictional information and fresh paraphrases. Include noisy rooms, low-end phones and interrupted turns. Record misheard times and responses by language before considering a pilot.
