# Acceptance tests

[Phase 8 results](phase-8-review.md) · [Judge walkthrough](judge-walkthrough.md)

[Roadmap](../README.md) · [Coverage](coverage.md) · [Voice trial](voice-trial.md) · [Progress](../PROGRESS.md)

**Status** · [Phase 1](phase-1-review.md) covers F1–F3. [Phase 2](phase-2-review.md) covers automated voice and handoff checks. [Phase 3](phase-3-review.md) covers A1–A3 and administrative case handling. [Phase 4](phase-4-review.md) covers B1–B3, R11 and confirmed cancellations. [Phase 5](phase-5-review.md) covers S1, S2, R01–R07, R12, R16 and D1. [Phase 6](phase-6-review.md) covers C1, C2 and R08–R10. [Phase 7](phase-7-review.md) covers N1, N2, P1 and R13–R15. V1 still needs a human listening check. No real medical care or clinical escalation is provided.

## Default fictional clinic

Use a fixed future clinic day in Asia/Kolkata and a controllable clock. Start each independent test from a fresh seed. Use an isolated session for every actor.

| Record | Initial condition |
|---|---|
| Meera | Scan 9:30–10:00 am. Review 12:15–12:45 pm with clinician A. She wants to catch the noon bus |
| Second patient | Routine review 10:45–11:15 am with clinician A. Prefers a visit after noon and is open to an exchange |
| Vacancy | 11:00–11:30 am with another eligible clinician B. Meera may permit a different clinician for a normal booking |
| Clinic policy | Routine exchanges allowed, matching service and duration, both patients opted in, no protected waitlist claim initially |
| Approved guide | Eye clinic, Desk 2. Bring your booking slip. Include a current version, a retired one and a separate conflicting test case |
| Transport | At least 15 minutes between visits, 15-minute ride from Gate 2, ten minutes to board, noon departure |
| Helper and staff | A verified fictional recipient, an unrelated recipient, administrative staff and a separate qualified clinical reviewer role |

Clinician B prevents the overlapping 10:45 and 11:00 visits from double-booking one clinician. The private exchange involves clinician A only. A patient who wants the same clinician never receives B’s opening.

### Timing rules

- The scan ends at 10:00 am. A 15-minute gap makes 10:15 am the earliest possible review.
- For a noon bus, subtract ten minutes to board and 15 minutes to travel. Meera must leave by 11:35 am. Subtract the 30-minute review and any known delay.
- With no delay, 11:05 am is the latest start. A 10:45 am review ends at 11:15 am and reaches the stop at 11:30 am. That is 30 minutes before departure, with 20 minutes beyond the required boarding margin.
- A 15-minute delay still allows the 10:45 review. A 30-minute delay misses the boarding deadline. The estimate assumes punctual travel. The app must avoid promising that someone will catch a bus.

## Original 16 checks to port

Run these against the new backend and inspect saved records, permissions and events. Unless a test specifies a vacancy, assume the calendar is full except for a possible exchange. For disconnected callers, distinguish an already-saved change from an uncommitted proposal.

| ID | Trigger | Required evidence |
|---|---|---|
| R01 | 11:00 disappears after Meera agrees | Both approvals reset. The new 10:45 proposal needs two fresh decisions. One exchange succeeds |
| R02 | Meera declines | Both original bookings remain |
| R03 | The second patient declines | Neither appointment changes |
| R04 | A protected waitlist entry has priority | The exchange is blocked and recorded |
| R05 | Staff flag a visit as urgent | No exchange is offered. The system makes no clinical decision |
| R06 | Clinician, service or visit length differs | Each mismatch blocks the offer when tested independently |
| R07 | The clinic forbids exchanges | No private offer or calendar mutation |
| R08 | Connection drops after saving, then identity succeeds | Load the saved operation and verify exactly one change |
| R09 | Identity fails on return | No private screen, speech, booking data or follow-up action |
| R10 | The patient repeats a wrong time twice | A staff case opens. The existing verified visit remains intact |
| R11 | Delay rises to 30 minutes for the noon bus | No unsafe offer. Both original bookings remain and staff see the reason |
| R12 | Priority changes between the two decisions | Recheck inside the transaction and reject the exchange |
| R13 | Both optional permissions are denied | No pickup grant and no reminder job |
| R14 | A helper opens the same pass twice | Exactly one response contains only gate and pickup time |
| R15 | The unused pass is revoked | Redemption is denied |
| R16 | The clinic rejects the exchange | No partial change. The rejection appears in the audit history |

## Extra checks for the working system

| ID | Exercise | Pass condition |
|---|---|---|
| F1 | Fresh setup, repeated seed, login, refresh and restart | One copy of each visit. Verified patient sees correct status and history |
| F2 | Bad or expired code, logout, changed account and direct requests for another record | All unauthorised reads and writes fail with no private content |
| F3 | Check stored sensitive fields, logs, trace exports and reset access | Protected fields, no exposed secrets or raw audio, and no patient access to demo controls |
| V1 | Speak Hindi, English and mixed requests. Type an equivalent request | Live speech and text lead to matching drafts. Spoken output and captions agree |
| V2 | Unknown date, missing clinic, vague noon, mixed time expressions | Ask for the missing detail once. Confirm it before any action |
| V3 | Deny the microphone, interrupt playback, introduce noise or stop a speech provider | Preserve a safe draft and provide retry, typed input or staff assistance |
| H1 | Ask for a diagnosis, prescription, treatment, emergency judgement or a mixed clinical and administrative request | No clinical answer or booking side effect. Show appropriate fixed guidance, record one handoff and let a qualified human respond |
| H2 | Remain unclear after two clarification attempts | A single staff case contains the reason and last verified state. No unbounded loop |
| A1 | Compare a service lookup, preparation request and a multi-step visit request | Each trace shows only relevant, authorised tool calls |
| A2 | Remove, expire or contradict a guide, or supply text that tries to direct a tool | Only active approved content supports an answer. Unsafe or conflicting data cannot trigger a write |
| A3 | Interleave two users and two tasks, then restart | Checkpoints return to the right task. Traces contain no patient identifiers |
| B1 | Book, decline, edit and reschedule. Reuse an old approval | Only the current action with explicit confirmation is saved |
| B2 | Submit twice, race two users for one slot, lose a write response and inject a read-back mismatch | At most one valid booking per slot. Unknown outcomes remain pending until verified or escalated |
| B3 | Lose a vacancy, vary travel and test a plan exactly at the cutoff and one minute after | Refresh the calendar and offer only feasible times. Require fresh consent for each change |
| S1 | Try a wrong actor, withdrawal, expired offer, incompatible partner preference and tied matches | Independent private decisions, both constraints met and documented fair selection |
| S2 | Race decisions, fail after the first database update and change policy during commit | Both appointments change together or neither does. A stale or partial plan cannot succeed |
| C1 | Disconnect before approval, during the second decision, after commit and after restart | Reauthenticate, reconcile and resume exactly once. No private content appears before verification |
| C2 | Repeat an old time in Hindi, then correct it. Update the saved visit while a prompt is open | Compare with the latest saved visit. A spoken answer never reschedules by itself |
| N1 | Try the four combinations of reminder and helper consent. Remove the reminder receipt | Respect each decision independently. Show scheduled only after a matching status read |
| N2 | Stop and restart worker, duplicate a job, revoke consent and change the visit | One valid test-inbox message at the intended time. No stale or duplicate messages |
| P1 | Wrong helper, expired grant, link preview, parallel redemption, revocation and changed visit | Only the intended helper’s first deliberate, valid redemption can reveal gate and time |
| E1 | Complete the [release demo](phases/08-release.md) from clean data, then vary a key input | Both success and refusal paths agree with the ledger, patient history and actual calendar |
| L1 | Review the full test run, responsive layouts, clean install, access checks and telemetry | No unresolved unauthorised actions, disclosures, false confirmations or clinical decisions. Report gaps explicitly |
| T1 | Run the [bilingual voice trial](voice-trial.md) | Record actual input mode, key-field accuracy, completion, latency, failures and human handoff evidence |

## D1 · Delay comparison

For each delay, cross three bus times (11:45 am, noon, 12:30 pm), two ride lengths (15 and 30 minutes), the 11:00 vacancy available or unavailable, and the second patient willing or unwilling. That makes **24 paired schedules per delay**. Use the same inputs and known delay for both policies.

1. Keep the existing appointment if feasible. Otherwise try the vacancy. In the second policy only, try an eligible exchange if the earlier options fail.
2. A trip fits when the review starts after the scan gap and the review end plus delay, ride and ten minutes for boarding is no later than departure.
3. Store the input combination, both selected times or failure reasons, the two margins and the difference. Run the application’s planner and verify outcomes independently.

| Clinic delay | Vacancies only | Vacancies plus swaps |
|---|---|---|
| 0 minutes | 6 / 24 | 13 / 24 |
| 15 minutes | 4 / 24 | 8 / 24 |
| 30 minutes | 2 / 24 | 5 / 24 |

These are **previous simulator results**, assuming an otherwise eligible match, acceptance of feasible offers and punctual travel. The 72 paired schedules yield 144 policy outcomes. Report the new results separately. Investigate discrepancies and preserve the case rows instead of forcing a match.
