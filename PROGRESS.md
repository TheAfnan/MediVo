# Medivo · Release history

[Roadmap](README.md) · [Acceptance tests](docs/acceptance.md)

| Phase | Permission | Build | Evidence |
|---|---|---|---|
| [1 · Patient access](docs/phases/01-foundation.md) | Approved | Ready for review | [Report](docs/phase-1-review.md) |
| [2 · Voice](docs/phases/02-voice.md) | Approved | Ready for review | [Report](docs/phase-2-review.md) |
| [3 · Agents](docs/phases/03-agents.md) | Approved | Ready for review | [Report](docs/phase-3-review.md) |
| [4 · Booking](docs/phases/04-booking.md) | Approved | Ready for review | [Report](docs/phase-4-review.md) |
| [5 · Swaps](docs/phases/05-swaps.md) | Approved | Ready for review | [Report](docs/phase-5-review.md) |
| [6 · Recovery](docs/phases/06-recovery.md) | Approved | Ready for review | [Report](docs/phase-6-review.md) |
| [7 · Follow-up](docs/phases/07-follow-up.md) | Approved | Ready for review | [Results](docs/phase-7-review.md) |
| [8 · Release](docs/phases/08-release.md) | Approved | Ready for review · human calls pending | [Results](docs/phase-8-review.md) |

## Phase 1 review · 2026-12-27

- Delivered a responsive bilingual portal with one-time codes, operator inbox, two patient sessions, saved visits, past visits, activity history and sign-out.
- [Launch and test instructions](RUN.md) · [Verification report](docs/phase-1-review.md)
- All 14 backend tests and 12 browser checks passed. The first browser run stopped after reconnecting only the patient tab. Retesting included both the inbox and patient tab.
- Local test data only. The product has no speech integration, appointment edits, live SMS or real patient records in this phase.
- Phase 2 was subsequently approved on 27 December 2026.


## Phase 2 review · 2026-12-27

- Built multilingual speech intake, editable captions, spoken replies, time clarification, encrypted drafts and a separate staff acknowledgement queue.
- [Instructions](RUN.md) · [Test evidence and limitations](docs/phase-2-review.md)
- Final automated results include 66 backend checks, 12 portal browser checks, seven assistant browser scenarios and 12 synthetic audio samples. Earlier runs misread a Hindi verb, a Hinglish service and a Hindi history query. The report details the fixes and reruns.
- V1 has automated coverage only. Live human microphone use, perceived pronunciation and the human 40-call trial are still open. The server holds synthetic data only.
- Phase 3 was subsequently approved on 27 December 2026.

## Phase 3 review · 2026-12-27

- Delivered multilingual clinic search, provider clarification, versioned visit guides, patient-specific visit verification, saved requests, redacted tool steps and administrative handoffs.
- [Try it](RUN.md) · [Tests, evidence, limitations and fixes](docs/phase-3-review.md)
- The main server suite passed 101 tests. A focused rerun passed 57 checks, including the new decoder and history cases. All 7 clinic and 12 portal browser checks passed. Six other assistant checks passed immediately and the Hindi history check passed after a fix and targeted rerun. Nine synthetic recordings passed on the isolated server and again on the preview server.
- Added recognition variants for misheard Hindi and Hinglish terms. Separated concurrent test database resets and moved planner warm-up off the startup path. The human voice trial remains open.
- Phase 4 was subsequently approved on 27 December 2026.

## Phase 4 review · 2026-12-27

- Delivered Hindi, English and Hinglish booking, rescheduling and cancellation, spoken read-backs, a date and time picker, separate approval, persistent history and verified results. Added Riya Singh for a fresh booking demo.
- Rechecked Meera’s bus deadline after a lost slot and a delay. The demo can offer a second vacancy or refer the matter to staff. Each changed offer requires new approval.
- All 135 backend tests, 12 appointment browser checks and 12 portal browser checks passed. The selected synthetic speech suite passed 18 turns across nine changes. Six short approval captions were flagged. A real speaker trial remains open.
- [Try it](RUN.md) · [Screens, test evidence and remaining limits](docs/phase-4-review.md)
- Phase 5 was subsequently approved on 27 December 2026.

## Phase 5 review · 2026-12-27

- Delivered separate opt-in and offer consent in two authenticated sessions. Changes require two current approvals, one calendar transaction and verification of both records. An unresolved result goes to staff.
- The 179-test server suite passed. All 11 focused language and consent checks passed after the final fix, including four new tests. The 10 browser checks passed. A separate microphone test covered a Hindi refusal, an English approval and a final “Yes, confirm” spoken in the Hinglish session.
- All 36 selected synthetic turns reached their expected state. The recognizer marked 20 captions uncertain. A human voice trial is still needed. Matching found 14 additional feasible journeys across 72 simulated schedules.
- [Try the swap](RUN.md#try-a-private-swap) · [Verification, screenshots and limitations](docs/phase-5-review.md)
- Phase 6 was subsequently approved on 27 December 2026.

## Phase 6 review · 2026-12-27

- Delivered interrupted call recovery, fresh sign-in, saved appointment checks, spoken and typed repeat-back, corrections and separate staff reviews per visit. The demo uses fictional schedules.
- The 221-test regression run passed. All 10 language checks and 52 focused checks and 39 final speech parsing checks passed, covering 236 distinct server cases across runs. All 14 browser checks passed.
- Six selected synthetic recordings were transcribed, and nine replies were generated. Both short Hindi clips triggered uncertainty warnings. Chromium used a virtual mic for English, Hindi and Hinglish. Testing with real speakers remains open.
- [Try recovery](RUN.md#resume-a-call) · [Results, screenshots and limitations](docs/phase-6-review.md)
- Phase 7 was subsequently approved.

## Phase 7 review · 2026-12-27

- Added separate reminder and pickup decisions, signed-in test inbox, background delivery, two authenticated fictional helpers, single-use access and invalidation after a calendar change.
- The two overlapping server runs covered 271 distinct checks. All 15 synthetic voice turns and 13 browser checks passed. Five captions had uncertainty flags. Human speaker validation remains open.
- [Try the demo](RUN.md#reminders-and-one-time-pickup) · [Validation and limitations](docs/phase-7-review.md)
- Phase 8 was approved subsequently.


## Phase 8 review

Added an isolated rehearsal, staff-controlled simulated delivery, the journey timeline and a repeatable walkthrough with database checks. Refined time recognition, verification and consent handling. See [measurements and limitations](docs/phase-8-review.md). The project has no live SMS service or clinic integration. A human microphone trial is still needed.

## Phase 8 voice fixes · 0.8.1

Corrected the Hindi travel duration and the Hinglish timed approval. The same recorded fixtures improved from 38/40 to 40/40 next actions, with zero false confirmations. [Inspect both replays](docs/phase-8-review.md#voice-fixes-in-081) and the remaining live-speaker trial. No production messaging or hospital service is enabled.
