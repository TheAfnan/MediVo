# Medivo · Private swaps

[Try the demo](../RUN.md#try-a-private-swap) · [Scope](phases/05-swaps.md) · [Acceptance tests](acceptance.md) · [Progress](../PROGRESS.md)

**Both patients must approve the exact time.** Agreement to search lets Medivo look for a match. Each patient then sees and hears only their own change. The two approvals must belong to different signed-in patients and match the current, unexpired offer.

## What changed on the calendar

This [recorded test](../evidence/phase5-consent.json) uses two independent sessions and one fictional clinic. All times are IST. Meera’s 9:30 am eye scan stays booked throughout.

| Checkpoint | Meera’s eye review | Arjun’s eye review | Saved swaps |
|---|---|---|---|
| Before search | 12:15 pm | 10:45 am | 0 |
| Match found | 12:15 pm | 10:45 am | 0 |
| Only Meera approves | 12:15 pm | 10:45 am | 0 |
| Both approve and Medivo verifies the records | **10:45 am** | **12:15 pm** | **1** |

The [dashboard](../evidence/phase5-dashboard.png) opens a [time picker](../evidence/phase5-window.png). Select morning, lunchtime or custom start times. A [search](../evidence/phase5-searching.png) lasts up to 20 minutes. An offer lasts up to five minutes and cannot outlive either search or the appointments. Declining, withdrawing, editing the range or letting the offer expire cancels the pending exchange for both people.

[Meera’s offer](../evidence/phase5-offer.png) · [Arjun’s Hindi offer on mobile](../evidence/phase5-offer-hindi.png) · [One approval](../evidence/phase5-approved.png) · [English receipt](../evidence/phase5-verified.png) · [Hindi receipt](../evidence/phase5-verified-hindi.png) · [Updated calendar](../evidence/phase5-calendar.png)

## What protects the two bookings

- **S1 · Consent and privacy.** The server checks the patient, request version and a unique key for that patient's offer. The other patient’s identity, contact details, request, travel needs and decision are absent from patient responses and activity logs. A third account cannot view or approve the offer. Repeating a response from one account cannot supply the second vote.
- **S2 · All-or-nothing updates.** On approval the service checks both original records, availability, policy, timing and current permissions again. A single transaction replaces both visits and writes one history entry per patient. The tests cover simultaneous replies, a competing ordinary edit and an interrupted write. After saving, Medivo compares both originals and replacements with the receipts. A discrepancy requires staff review. A staff recheck reads the records again without repeating the swap.
- **R01–R03 · Lost opening and refusal.** When the 11:00 am vacancy disappears, Meera’s earlier approval cannot authorize the 10:45 am swap. She must join the search and approve the new time. The other patient must also approve. With the seeded scan, a 15-minute ride and ten minutes for boarding, the new review leaves a 20-minute margin for the noon bus. Either person can decline.
- **R04–R07, R12, R16 · Eligibility.** Medivo checks ordinary vacancies first. It pairs eligible requests in order of joining, with a stable ID for ties. Appointments must match on date, clinician, service, location and duration. Both windows, other visits and any travel deadline must fit. A protected waitlist, staff-set priority, policy change, an unsupported calendar or a clinic rejection blocks the swap. The assistant makes no clinical priority decisions.

## Speech, browser and server checks

- [Recorded speech](../evidence/phase5-audio.json) completed **36 of 36 turns** with real transcription and spoken reply generation. English, Hindi and Hinglish each covered one refusal and a fresh successful exchange. The test compared both calendars after each turn. It used 15 selected synthetic clips, including repeated short responses.
- The recognizer flagged **20 of 36 captions** as uncertain. Twelve were search confirmations, six were offer approvals and two were requests for noon. Some early recordings of “swap” and “स्वैप” were misheard. In the portal, recording produces an editable caption. The patient must check it and press **Send**. A recording alone cannot change a booking.
- [Two-session browser checks](../evidence/phase5-browser.json) passed all **10 checks**. They included a refusal, new offers, English and Hindi audio uploads, a refresh after success, five screen widths from 320 to 1366 pixels and four automated accessibility scans. Manual assistive technology testing remains open.
- The [server suite](../evidence/phase5-backend.txt) passed 179 tests. The [focused rerun](../evidence/phase5-language.txt) passed 11 after the language fix. Four were new, bringing the total to **183 distinct tests**. They cover language changes after a local or remote decline and all three sets of previously recognized captions. The production frontend build and Python lint checks passed.
- The [virtual microphone test](../evidence/phase5-mic.json) used the recording button, real transcription, editable captions, explicit Send and browser playback. A Hindi refusal kept both old visits. In the next round an English approval left both calendars unchanged, and the second patient still had to approve. The final run used four recordings for three decisions. The first Hinglish reply was unclear. A separate “Yes, confirm” completed that decision, and the assistant read back the verified result in Hinglish. Search setup used the authenticated API.
- [Preview checks](../evidence/phase5-preview.txt) verified both sign-ins, the staff and inbox credentials, separate preferred ranges and unchanged original appointments on the running service. Mutating tests used isolated databases.

An early test found that “confirm booking” during a swap opened an unrelated booking. The assistant now keeps the current offer open for ambiguous answers. That case, “yes but a different day”, “हाँ शायद” and “haan lekin kal” were retested without granting consent.

The first microphone run exposed a language issue. After a Hindi refusal the next English request still received a Hindi reply. Auto mode now detects the language of a fresh request while retaining the current language for short answers. In another run the English caption was clipped to “I accept the swa.” The offer stayed open. The test now leaves a longer pause before stopping the mic and allows a fresh recording if the caption is unclear. No partial phrase was added to the consent list.

Hinglish was the least reliable microphone case. The short “Haan, confirm kar do” clip passed the direct audio test. In a separate browser run, three microphone captures produced garbled captions. The assistant kept the offer open each time. Several other synthetic pronunciations were also unreliable. Check the words before sending. Repeat the answer, correct the text or use the offer button if needed. A separate “Yes, confirm” can be spoken in a Hinglish session.

## D1 · Can more patients catch their bus?

The [72 paired synthetic schedules](../evidence/phase5-delay.csv) varied departure time, ride duration, vacancy, willingness to match and clinic delay. The same inputs were run with each policy. The test checked the planner’s choices against an independent calculation of the last feasible review start.

| Clinic delay | Vacancies only | Vacancies plus matching | Additional feasible journeys |
|---|---:|---:|---:|
| None | 6 / 24 | 13 / 24 | 7 |
| 15 minutes | 4 / 24 | 8 / 24 | 4 |
| 30 minutes | 2 / 24 | 5 / 24 | 3 |
| **Total** | **12 / 72** | **26 / 72** | **14** |

These results match the planned baseline. They count feasible offers under the simulation. Actual completion still depends on two patients agreeing. The sample does not measure real clinic outcomes.

## Limits

This is a prototype with a fictional calendar, test inbox and local speech models. It has no live hospital or telephone integration. The test inbox is a privileged demo tool. Keep its PIN private and use only fictional information. The [human voice trial](voice-trial.md), physical microphone tests, noisy rooms, different accents and human evaluation of pronunciation remain open. Phase 6 awaits approval.
