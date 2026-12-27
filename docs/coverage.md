# Feature coverage

[Roadmap](../README.md) · [Test catalogue](acceptance.md) · [Status](../PROGRESS.md)

Phases [1](phase-1-review.md), [2](phase-2-review.md), [3](phase-3-review.md), [4](phase-4-review.md), [5](phase-5-review.md) and [6](phase-6-review.md) have automated verification reports. The human voice trial remains open. See also [Phase 7](phase-7-review.md) and [Phase 8](phase-8-review.md). Each phase number identifies when the behaviour becomes testable or reaches full scope.

## GENISYS ’27 · PS 03

The rows below follow the eleven capability bullets on pages 8–9 in order. Status and history have separate checks.

| # | Requirement | What a judge can observe | Phase | Check |
|---|---|---|---|---|
| 1 | Voice or text, regional and mixed speech | Live Hindi, Hinglish and English input, language override, captions and spoken replies | 2 | V1–V3 |
| 2 | Recognise the administrative task | Distinguish new booking, rescheduling, service search, missing details, instructions, history and reminders | 2–4, 7 | V2, A1, B1, N1 |
| 3 | Specialised agents | Intake, clinic guide, appointments, verification and reminders coordinate through a shared task | 3–7 | A1, A3, B2, N1 |
| 4 | Interact with approved services | Separate clinic directory, calendar, status and notification tools return inspectable results | 1, 3–7 | F1, A1, B2, N1 |
| 5 | Find availability and alternatives | A taken slot triggers a fresh query and a new proposal | 4–5 | B3, R01 |
| 6 | Collect and verify patient details | A code unlocks only the caller’s visits. Missing information is requested once | 1–2 | F1, F2, V2 |
| 7 | Confirm important changes | A specific patient confirms the exact date, time, clinic and action before saving | 4–5 | B1, S1, R02–R03 |
| 8 | Approved preparation information | A current clinic source supports the desk and booking slip instructions | 3 | A2 |
| 9 | Schedule and verify follow-up | A queue receipt and a separate status read confirm creation. Test delivery has its own state | 7 | N1, N2 |
| 10 | Give clear status updates | Patient sees proposed, pending, verified or staff review states in their language | 1–7 | F1, V1, B2, H1 |
| 11 | Maintain administrative history | Return later to see your own saved activity and resume the right task | 1, 3, 6 | F2, A3, C1 |
| 12 | Consent, minimal data, access, secure storage, audit and escalation | Restricted views, redacted traces, separate consent receipts and a staffed review queue | 1–8 | F2, F3, H1, P1, L1 |

## Agentic behaviour and safety

| What the brief asks for | Proof in the prototype | Check |
|---|---|---|
| Plan and execute across tools | A single request finds a service, checks timing, asks permission and verifies the saved result | A1, B1, E1 |
| Coordinate and recover from conflicts | A tool reports a lost slot or uncertain save. The planner picks a fresh search or a status lookup as appropriate | B2, B3, R01 |
| Understand → plan → delegate → execute → verify → replan | A redacted event timeline shows actual choices, results, retries and human decisions | A3, E1 |
| Preserve context | Distinct tasks survive restart and resume only after verification | A3, C1, R08–R09 |
| Escalate clinical or uncertain requests | No diagnosis, prescribing, treatment selection or emergency triage. A person can take over | H1, H2, R10 |

## Medivo’s five standout features

| Promise from the deck | Demo | Phase | Check |
|---|---|---|---|
| Plan the whole trip | 9:30 scan → 10:45 review → 11:15 pickup → 11:30 arrival for noon | 4–5 | B3, D1, E1 |
| Private exchange | Both patients approve in different sessions. Neither can skip the waitlist | 5 | S1, S2, R01–R07, R12, R16 |
| Resume a dropped call | Recover after the calendar saves but before the caller hears success | 6 | C1, R08–R09 |
| Catch a misheard time | The patient repeats 12:15. Medivo corrects it to 10:45 using the saved visit | 6 | C2, R10 |
| One-use pickup pass | A verified helper sees only Gate 2 and the pickup time. The second attempt fails | 7 | P1, R13–R15 |

## Judging evidence

| Deck | Evidence to prepare for the final review |
|---|---|
| Slides 1–3 | A complete Meera journey and a second patient who can independently refuse |
| Slides 4–6 | A live execution trace with tool inputs reduced to safe summaries, verified outputs and a changed plan |
| Slide 7 | A blocked waitlist conflict, denied helper access, a clinical handoff and a redacted audit entry |
| Slide 8 | A real microphone test, a recovery after restart and the completed phase log |
| Slide 9 | Fresh regression results, paired delay comparison and an honest voice trial report |
| Slide 10 | A rehearsable live demo with a second run that has a different outcome |
