# Phase 6 · Call recovery and spoken verification

[Roadmap](../../README.md) · [Progress](../../PROGRESS.md) · [Test scenarios](../acceptance.md)

**Phase 6 approved on 27 December 2026. Ready for review.** [Results, screenshots and limits](../phase-6-review.md)

**What you’ll try** — Disconnect immediately after an exchange is saved. Return, confirm identity and hear the actual appointment time. Say “सवा बारह” when the visit is at 10:45 am. Hear the correction and repeat “पौने ग्यारह”.

## Build

- Create checkpoints before approval, while waiting for a second decision, after a submitted operation and after verification. Save the request ID, proposal version and minimal state. Make interruptions reproducible through the test controls.
- Stop the microphone and speech playback on disconnect. Lock private content. On return, require fresh identity verification before showing or reading a visit. A caller using a different account cannot inherit the task.
- Read the saved operation and current booking before choosing the next action. Resume a valid pending task, refresh an expired offer, reconcile a saved write or ask staff about an uncertain result. Prevent duplicate bookings.
- After a verified booking, ask the patient to repeat the saved time. Parse spoken and typed answers in Hindi, Hinglish and English, including AM/PM. Compare with the current saved date and time. An ambiguous answer requires clarification.
- Correct the first mismatch. On a second mismatch, pause optional follow-up and send a staff case with the last verified status. A wrong repeat-back must never edit or cancel an appointment.
- Allow a user with a speech or hearing difficulty to complete the same verification by typing. Show the confirmed visit, trip and status in history.

## Demo for review

1. Disconnect after the database commit and before the confirmation screen. Fail the first returning identity check. No private information should appear or play.
2. Return with the right account, retrieve the booking and confirm exactly one operation occurred.
3. Repeat the old time once, then the correct time. In a second run repeat the wrong time twice and inspect the staff queue.

## Acceptance

- [x] **C1** — Recovery works before approval, while waiting, after a lost response and after a server restart. The caller cannot reuse an expired offer.
- [x] **C2** — Voice input through a virtual microphone and typed repeat-back both check the latest saved time. An edited booking invalidates an old prompt.
- [x] **R08–R10** — Reconnection, failed identity and two incorrect repeats produce the expected outcomes.
- [x] Show a redacted trace with one booking change, the successful recheck and the count of repeat-back attempts.

**Stop for review.** [Phase 7](07-follow-up.md) adds independent reminder and pickup permissions.
