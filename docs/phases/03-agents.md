# Phase 3 · Agents, clinic search and instructions

[Roadmap](../../README.md) · [Progress](../../PROGRESS.md) · [Architecture](../architecture.md)

**Approved on 27 December 2026.** [Implementation results and limitations](../phase-3-review.md)

**What you’ll try** — Ask “Eye scan kahan hoga, aur kya laana hai?” Medivo searches the clinic directory and retrieves the current visit guide. Inspect the source behind “Desk 2” and “Bring your booking slip.”

## Build

- Connect intake to a LangGraph planner. Choose a tool based on the goal, known facts and the previous tool result. Persist a versioned checkpoint for each patient task.
- Implement a clinic guide that searches approved services, locations, doctors and versioned preparation instructions in both languages. Include at least two clinics or departments and similar provider names so disambiguation is testable.
- Connect the verification agent to the read-only visit status service. Show confirmed details only for the verified caller. Route write requests to a pending draft until their phase is built.
- Display the source, revision and applicable service for an instruction. Missing, stale or inconsistent records require clarification or staff review. Never invent preparation advice.
- Add a staff worklist with claim, status, resolution and patient-visible updates. Provide a separate redacted trace of tools selected, outcomes, checkpoints, approvals and next actions. Show events without exposing model reasoning or another person’s data.
- Register only usable tools. Appointment writes join in Phase 4 and reminders join in Phase 7. Keep an active task separate from a new question.

## Demo for review

1. Ask for an eye clinic, filter by a named doctor, then ask what to bring. Check the selected guide and a linked visit.
2. Ask a follow-up without repeating the clinic. Open a second task and return to the first.
3. Expire the guide and repeat the question. Show the handoff and a staff acknowledgement. Simulate a directory outage and inspect the bounded retry.

## Acceptance

- [x] **A1** — Different natural requests produce different, relevant tool sequences. A simple lookup does not trigger a booking.
- [x] **A2** — Answers match the active authorised source. Conflicting, expired and instruction-like content cannot cause unsafe actions.
- [x] **A3** — Two tasks and two users retain distinct context across refresh and restart. The trace matches the actual calls.
- [x] **H1** — Staff can claim and resolve an administrative case. An unauthorised viewer cannot access it.
- [x] Deliver one successful and one failed lookup with the matching event trace and no raw private content.

**Stop for review.** [Phase 4](04-booking.md) adds calendar changes and trip planning.
