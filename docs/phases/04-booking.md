# Phase 4 · Booking, travel and replanning

[Roadmap](../../README.md) · [Progress](../../PROGRESS.md) · [Test scenarios](../acceptance.md)

**Approved on 27 December 2026.** [Review evidence](../phase-4-review.md). Includes cancellation by voice with explicit confirmation.

**What you’ll try** — Make a new appointment, then help Meera plan around the noon bus. Remove the offered 11:00 am slot after she agrees. Watch the planner query the calendar again and either offer a valid alternative or ask staff.

## Build

- Support a fresh booking and rescheduling or cancellation of an existing visit by speech or text. Resolve patient, service, location, clinician, date, time and duration before presenting a proposal.
- Implement availability, appointment writes and independent status reads through the clinic service. Use capacity constraints, version checks and a stable request ID. Multiple submissions must yield a single effect.
- Plan backwards from the bus deadline. Account for visit order, clinic delay, appointment duration, the gap between visits, travel and boarding time. Keep a suitable existing booking before searching for openings.
- Explain alternatives with the new time and travel margin. Read the exact proposed change back. Allow decline, correction or a new search before saving. Bind confirmation to this patient and proposal version.
- Recheck availability under a transaction. On a known conflict, discard consent and search again. Use a configurable second vacancy for this phase. When no slot fits, preserve the original and escalate. Private exchanges arrive in Phase 5.
- After a save, compare the status tool’s response with the requested change. On a timeout look up the same operation first. Display pending verification on a mismatch. Keep the patient’s history accurate.

## Demo for review

1. Book a routine appointment for a fictional user with no existing visit. Confirm one slot twice and verify only one booking exists.
2. Run Meera’s noon-bus scenario. With a 15-minute ride, 10 minutes to board and a 30-minute review, show the latest safe start of 11:05 am.
3. Remove 11:00 am during approval. Offer a seeded 10:30 am vacancy in a separate test run with no conflicting visit. Require new approval.
4. Repeat with a full calendar, then lose the network response after a successful save. Show how the two cases differ.

## Acceptance

- [x] **B1** — New booking, rescheduling, refusal and corrections all respect verification and the current offer.
- [x] **B2** — Concurrent bookings, repeat clicks and lost responses produce one valid calendar state. Unknown outcomes never display success.
- [x] **B3** — A lost slot forces an actual calendar read. No invalid proposal, ignored delay or stale consent reaches the database.
- [x] **R11** — A 30-minute delay blocks the unsafe noon-bus plan. The staff case explains why.
- [x] Show the before/after record, timing calculation, approval event and independent verification in the handoff.

**Stop for review.** [Phase 5](05-swaps.md) adds the private exchange when vacancies fail.
