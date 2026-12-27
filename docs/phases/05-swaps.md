# Phase 5 · Private appointment exchange

[Roadmap](../../README.md) · [Progress](../../PROGRESS.md) · [Test scenarios](../acceptance.md)

**Phase 5 approved on 27 December 2026.** [Review the test results](../phase-5-review.md) · [Try both accounts](../../RUN.md#try-a-private-swap)

**What you’ll try** — In one browser Meera requests an earlier review. In another, the second patient asks for a lunchtime appointment. Each sees only their own proposed change. Both must approve before anything moves.

## Build

- Let each patient opt into exchange matching and choose acceptable windows. Record a separate decision for the actual offer. Opting into matching alone never moves a visit.
- Search only after checking that ordinary vacancies cannot satisfy the request. Enforce clinic permission, active bookings, the same clinician, service and duration, routine status, staff-entered priority and waitlist rules. Never infer clinical urgency.
- Evaluate both patients’ constraints. Choose among equally eligible matches using a documented fair order, such as eligible wait time. Keep counterpart identifiers and reasons private.
- Present separate, expiring offers. If an offer changes or expires, discard prior approvals. Support withdrawal, refusal and a no-response timeout. Preserve the two original visits until a successful commit.
- Lock both bookings and recheck versions, timing, policy, waitlist state and approvals. Exchange in one transaction. Block the operation if the calendar cannot guarantee both updates together.
- Read back both appointments through the verification service before reporting success. On a post-save discrepancy, show an unresolved status and create a staff case. Never attempt a blind second exchange.

## Demo for review

1. Offer 11:00 am to Meera. Make it disappear as she accepts. Check that her old approval is cleared.
2. Propose 10:45 am to Meera and 12:15 pm to the other patient. Inspect each view separately. Accept only one and check the calendar is unchanged.
3. Approve the second offer. Verify both visits and a single exchange record.
4. Reset. Have the second patient decline, then repeat with a newly protected waitlist entry between approvals.

## Acceptance

- [x] **S1** — Negotiation is private. Neither participant can view or submit the other’s decision. Opt-out, expiry and changed preferences cancel the offer.
- [x] **S2** — Simultaneous responses, forced transaction failure and concurrent appointment edits cannot cause a partial exchange or double booking.
- [x] **R01–R07, R12, R16** — All original swap and fairness cases pass against stored records and the real policy checks.
- [x] **D1** — Compare vacancies alone against vacancies plus exchanges at the three delay levels. Investigate differences from the baseline.
- [x] Supply two-session evidence, a redacted policy decision and before/after calendar checks.

**Stop for review.** [Phase 6](06-recovery.md) covers interruptions and verifying what the patient heard.
