# Phase 1 · Patient access and clinic data

[Roadmap](../../README.md) · [Progress](../../PROGRESS.md) · [Checks](../acceptance.md)

**Phase 1 complete.** [Test results and review](../phase-1-review.md)

**What you’ll try** — Open Medivo on a phone-sized screen, sign in as Meera, verify a one-time code and see a saved scan and review. Sign in as another patient in a separate browser. Each patient should see only their own visits.

## Build

- Set up the browser client, Python API and PostgreSQL database. Supply repeatable migrations, a health check, local launch instructions, a sample configuration without secrets and an isolated fixture reset.
- Carry over Medivo’s logo, navy and clinical blue. Prioritise the next appointment, readable times, high contrast, a Hindi/English switch and large touch targets. Provide loading, offline, empty and failed-login states.
- Seed two fictional patients, a helper and staff identities. Include a future visit day in the clinic’s time zone, Meera’s 9:30 am scan and 12:15 pm review, a second patient’s 10:45 am review, and an 11:00 am opening.
- Put the 10:45 am and 12:15 pm reviews with the same clinician. The overlapping 11:00 am opening belongs to another eligible clinician. Offer it only when the patient accepts that choice. See the [test catalogue](../acceptance.md).
- Provide a test-only code inbox with access separate from the patient page. Issue single-use, rate-limited challenges, expire sessions and enforce ownership on the server. Do not rely on a front-end role selector for access.
- Show the patient’s next visits, appointment status and administrative history. Protect stored fields, redact operational logs and clear sensitive data on sign-out. Keep this first milestone read-only for patients.

## Demo for review

1. Open two independent sessions. Try an invalid code, then use the correct code from the local test inbox.
2. Verify Meera’s times and the other patient’s different visit. Refresh and restart the service. Check both again.
3. Attempt a cross-account visit lookup and reuse an expired or already-used code. Show the denial and the redacted event.
4. Switch language and resize to a phone. Navigate the same journey with the keyboard.

## Acceptance

- [x] **F1** — A clean setup creates the fixtures exactly once. Restarting preserves records and does not duplicate visits.
- [x] **F2** — Wrong, expired and reused codes fail. Logout and cross-account requests reveal no protected data.
- [x] **F3** — Role checks, secure storage, history isolation, test reset boundaries and log redaction pass.
- [x] The core screens work at 360 px and desktop widths, with visible keyboard focus and no horizontal scrolling.
- [x] Deliver the working app, a launch guide, test results and a short walkthrough. Document any environment differences.

**Stop for review.** [Phase 2](02-voice.md) adds microphone input. Do not create pretend voice or booking controls in Phase 1.
