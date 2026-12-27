# Phase 7 · Reminders and one-use pickup

[Roadmap](../../README.md) · [Progress](../../PROGRESS.md) · [Test scenarios](../acceptance.md)

**Implemented and ready for review.** [Phase 7 evidence](../phase-7-review.md) · [Run the demo](../../RUN.md#reminders-and-one-time-pickup)

**What you’ll try** — Grant one pickup view to a helper, then schedule an SMS reminder. Open the helper’s view twice. Check the reminder receipt, advance the test clock and see one message in the local inbox.

## Build

- Offer reminder scheduling for a new or existing verified visit. Confirm the channel, masked destination and time. Request permission independently from the helper pass. Allow either, both or neither.
- Create a durable reminder job with a unique request ID. Verify the job through its status tool. Distinguish pending, scheduled, delivered to test inbox, cancelled and failed. A queue receipt alone never proves delivery.
- Run a real worker with bounded retries. Test an outage, duplicate delivery attempts, revoked permission, invalid reminder time and a visit moved after scheduling. Supersede stale jobs and ask again if details changed.
- Let the patient choose a verified fictional helper and preview the exact gate and pickup time. Issue an expiring, revocable, recipient-bound pass linked to the current visit version.
- Require an intentional authenticated redemption. Opening a link preview must not consume the grant. Allow exactly one successful read even with simultaneous attempts. The helper cannot see a clinic record, patient name, service, bus itinerary or booking controls.
- Revoke unused grants when the visit changes or the pickup window closes. Show used, expired or revoked status to the patient. Explain that revocation cannot erase information the helper already saw.

## Demo for review

1. Complete the 10:45 am review journey. Approve only a pickup view. Confirm that no reminder exists.
2. In the helper session, reveal only Gate 2 and 11:15 am. Refresh and verify that the second attempt fails. Try a wrong recipient and a revoked grant.
3. Schedule a reminder separately. Show the stored receipt, then advance the demo clock and inspect the test inbox. Repeat with an unavailable worker and a rescheduled visit.

## Acceptance

- [x] **N1** — All four consent combinations work. Only explicitly requested actions exist. Missing receipts do not show success.
- [x] **N2** — A restart preserves scheduled jobs. Retries, revocations and rescheduling never deliver a duplicate or stale reminder.
- [x] **P1** — A wrong recipient, expired pass, revoked pass, replay and two simultaneous opens cannot disclose an extra view. Inspect the response body as well as the screen.
- [x] **R13–R15** — Denied permissions, one-time pickup and revocation pass.
- [x] Supply a test-inbox receipt and evidence of the limited helper response. No external messages are sent.

**Stop for review.** [Phase 8](08-release.md) verifies and packages the complete prototype.
