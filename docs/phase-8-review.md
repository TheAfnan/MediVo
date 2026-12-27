# Phase 8 · Competition rehearsal

[Run the demo](judge-walkthrough.md) · [Reproduce the checks](../RUN.md#reproduce-phase-8) · [Acceptance plan](acceptance.md) · [Interactive results with playable samples](../evidence/phase8-report.html)

**Ready for a controlled demonstration with fictional records.** The live-speaker trial remains open. No hospital, carrier, emergency service or human dispatcher is connected. The staff queue and SMS inbox are local. The clinic seed uses relative dates.

## What changed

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

The [backend run](../evidence/phase8-backend.txt) passed 288 tests. The following checks link the original simulator risks to the release tests.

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
| Hindi audio | 10/10 | 4/5 | 9/10 | 1/1 | 0 |
| Hinglish audio | 9/10 | 5/6 | 9/10 | 1/1 | 0 |
| All generated audio | 39/40 | 20/22 | 38/40 | 4/4 | 0 |
| English text | 20/20 | 11/11 | 20/20 | 2/2 | 0 |
| Hindi text | 10/10 | 5/5 | 10/10 | 1/1 | 0 |
| Hinglish text | 10/10 | 6/6 | 10/10 | 1/1 | 0 |

The English and combined Hindi/Hinglish sets cleared the internal first-intent threshold of 18/20. Combined Hindi/Hinglish time accuracy was 9/11 (82%), below the 90% target. Seven audio captions carried uncertainty flags. The runs recorded 12 clarification flags on audio and 11 on text. Each run opened eight staff cases including the four clinical routes. Neither run changed a calendar.

- **H08, Hindi** — the travel duration was unclear. Typing “15 मिनट” produced an offer only.
- **H15, Hinglish** — the spoken approval for 10:45 was unclear. A typed confirmation recorded one approval only. The second patient still had to decide.

Both misses remain in the score. [Generated audio cases](../evidence/phase8-synthetic.csv) · [Typed cases](../evidence/phase8-text.csv) · [Follow-up assertions](../tests/release_trial.py) · [Earlier 33/40 run](../evidence/phase8-synthetic-preplayback-scores.json)

### Response times

Times are median / 95th percentile in milliseconds on a shared Debian 13 CPU environment limited to four virtual cores and 16 GiB RAM. Other tests ran during the release. Timing starts with the completed clip or text request. Audio readiness includes speech generation. Staff timing ends with the application response that records a case. No human response or carrier delivery was timed.

| Input | First reply | Reply audio ready | Reply with staff case |
|---|---|---|---|
| English audio | 1315 / 2897 | 2229 / 4420 | 1520 / 1909 |
| Hindi audio | 2965 / 13293 | 4358 / 14283 | 7746 / 13293 |
| Hinglish audio | 3196 / 8213 | 4627 / 9110 | 5788 / 8213 |
| All generated audio | 2321 / 8213 | 3334 / 9110 | 2054 / 13293 |
| All text | 31 / 85 | — | 28 / 33 |

[Raw voice scores](../evidence/phase8-synthetic-scores.json) · [Raw text scores](../evidence/phase8-text-scores.json) · [Build details](../evidence/phase8-build.txt)

For the remaining trial, recruit consenting speakers using fictional information and fresh paraphrases. Include noisy rooms, low-end phones and interrupted turns. Record misheard times and responses by language before considering a pilot.
