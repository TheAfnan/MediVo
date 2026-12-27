# Phase 8 · Testing and competition release

[Roadmap](../../README.md) · [Progress](../../PROGRESS.md) · [Acceptance tests](../acceptance.md) · [Voice trial](../voice-trial.md)

**Requires Phase 7 and approval for Phase 8.**

**What you’ll try** — Start from a clean setup. Deliver the full Meera story in a live browser call. Repeat it with a different time, refusal or waitlist change and prove the resulting database state.

## Build and verify

- Run unit, database, API, workflow and browser tests on an isolated seed. Exercise mobile and desktop layouts, keyboard-only controls, Hindi rendering, denied microphone permissions, empty states, slow responses and restarts.
- Port all 16 HTML simulation checks to the new application. Include concurrency, stale-plan, privacy, source integrity and unknown-outcome tests. Fix failures and rerun the affected suite and the full regression suite.
- Recreate the paired 24-schedule comparison at 0, 15 and 30 minutes of delay, saving case-level evidence. Explain any differences from the earlier simulator.
- Run the [40-call evaluation](../voice-trial.md). Report human microphone, recorded fixture and synthesised speech results separately. If live participants or device access are unavailable, record the remaining gap. Never count generated audio as a real patient trial.
- Check that the running system operates with local services and cached models after setup. Test provider outages and a restart during an exchange. Publish measured latency, task completion, handoff and false-confirmation counts with test context.
- Polish the patient, second patient, staff, helper and operator views. Keep operator controls out of patient sessions. Provide a clear indicator for all simulated integrations.

## Live demo sequence

1. Verify Meera and speak the last-bus request. Show the itinerary and why the current review misses the bus.
2. Accept 11:00 am, trigger a lost slot, and show Medivo requesting a fresh decision. Approve the two new visits from separate browsers.
3. Drop the connection after saving. Verify again. Repeat the wrong time once and correct it. Inspect the saved appointment.
4. Allow one pickup view and a reminder. Open the pass twice. Verify the scheduled message and the 11:30 am arrival estimate.
5. Reset. Protect the waitlist or introduce a 30-minute delay. Show no exchange, unchanged originals and a staff case.

## Release checks

- [x] **E1** — The success and refusal journeys complete through the actual UI and services. Every visible success has supporting read-back evidence.
- [x] **L1** — All critical safety checks pass. No unauthorised change, duplicate booking, false success, cross-account disclosure or autonomous clinical advice is accepted.
- [x] **D1, R01–R16** — Supply fresh results against the new build. Clearly identify failed, skipped or simulated checks.
- [ ] **V1–V3, T1** — Provide real microphone evidence and a voice report by language, including corrections and any missing human samples.
- [x] A clean installation, first launch, restart, fixture reset and a second full run succeed. Dependency versions, hardware requirements and model sources are documented.

## Final handoff

Provide the source, dependency locks, database migrations, synthetic seed, startup and reset instructions, configuration template, test reports, model and licence notes, short judge walkthrough and limitations. Include a downloadable archive without secrets, private audio or production data. Offer a preview separately.

**Stop for acceptance.** A clinic pilot, live SMS, real patient information and external publication require a separate decision.

[Phase 8 release results](../phase-8-review.md) · Live human microphone checks still open.
