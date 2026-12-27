# Medivo · Phase 7 review

> This is a historical report. In Phase 8 the delivery control moved to **Staff → Run delivery**.

[Run the demo](../RUN.md#reminders-and-one-time-pickup) · [Acceptance tests](acceptance.md) · [Evidence from the 10:45 review](../evidence/phase7-receipts.json)

## A quick demo

On the original demo calendar choose **Arjun Mehta**. Say **“Review se ek ghanta pehle SMS reminder chahiye.”** Medivo checks his 10:45 am review and reads back 9:45 am, SMS and the last four digits of the fictional number. Say **“Haan, confirm kar do.”** The receipt appears as scheduled until delivery. Select **Advance test clock** to see the local SMS. Close the assistant and open **Reminders & passes** to find it again.

Ask **“मेरे सहायक को लेने का समय दिखाना है।”** Choose Kavya Rao. Medivo reads back Gate 2 and 11:15 am. Grant a separate permission. Select **Try helper view** and authenticate as Kavya. A successful reveal consumes the permission. Leave the view and try again to verify the denial. Use a different unused pass to demonstrate revocation.

[Reminder offer](../evidence/phase7-reminder.png) · [Delivery](../evidence/phase7-delivery.png) · [One-time pass](../evidence/phase7-pickup.png) · [Helper phone view](../evidence/phase7-helper.png) · [Hindi approval](../evidence/phase7-hindi.png)

## What the checks established

| Check | Observed result |
|---|---|
| N1 and R13 | All four combinations of two independent approvals passed. Declining both left no jobs or passes. Missing receipts suppressed success. |
| N2 | A real-time job reached the inbox at or after its due time. A separate test re-opened the persistent queue in a new Python process. Concurrent workers created one message. A simulated transport outage rolled back the insert, backed off and stopped after three attempts. |
| Appointment changes | Cancellation, rescheduling and a two-party swap retired unused permissions. A previously approved time could not authorise a replacement. |
| P1 and R14 | A link preview made no patient request. The correct helper had one successful response across four concurrent attempts. Only the gate and pickup timestamp were returned. A wrong helper, incorrect PIN and replay received no details. |
| R15 | An unused pass could be revoked. An expired pass could not be redeemed. A completed view cannot be erased. |
| Browser | Chromium checked the sign-in and assistant controls, mobile Hindi layout, signed-in inbox and an isolated helper context. Checks covered widths of 320, 360, 390, 768, 1024 and 1366 pixels. Three automated accessibility scans reported no violations on the views tested. |

The regression run passed 267 tests. The final focused run passed 35 tests, including 4 new cases. These runs covered 271 distinct server tests in total. The final cases cover revocation during pickup, explicit refusal, a calendar question after creating a pass and the distinction between reminder and booking cancellations. The TypeScript build and Python lint checks passed.

### Appointment and helper receipts

In the [recorded scenario](../evidence/phase7-receipts.json), Meera completed the private swap, repeated the new 10:45 am review time and granted pickup only. The reminder count was zero at that point. The intended helper saw Gate 2 and 11:15 am. A separate decision scheduled a 9:45 am test message. Both receipts have the same reference. A second worker run added no message. The delivery timestamp is the actual time the test ran. The scheduled time is the visit-relative demo time.

### Voice checks

[15 audio turns](../evidence/phase7-audio.json) · [Browser microphone test](../evidence/phase7-mic.json) · [Voice controls](../evidence/phase7-microphone.png) · [Browser results](../evidence/phase7-browser.json)

The test sent five turns per language through the local transcription endpoint, authenticated dialogue, database and spoken reply endpoint. Each sequence requested a reminder, confirmed it, requested pickup, selected a helper and confirmed separately. Playback returned non-silent audio. The microphone trial in Chromium used a WAV-backed virtual device for English, followed by audio uploads in all three languages. The live preview login and initial calendar were [checked separately](../evidence/phase7-preview.txt).

Five of the 15 selected synthetic turns carried an uncertainty warning. Automatic transcription sometimes spelled a name phonetically or repeated a short confirmation. The assistant presents the verified helper and time before acting. The patient must check each editable caption and press Send. These tests establish working flows with selected samples. They do not establish accuracy with different speakers, noisy rooms or physical microphones.

### Scope

The prototype uses fictional visits, two fictional helpers and separate local PINs. The temporary demo shortcut in the private hosted preview covers only the two patient profiles. Local installations require ordinary patient sign-in. Helper authentication remains mandatory. A private preview URL requires access to that environment. Use **Try helper view** in the same panel for a quick demo.

Messages are written to a local test inbox. No SMS carrier, personal contacts, external delivery, hospital integration or public hosting is involved. The worker runs while the server is awake. A suspended server checks overdue jobs on wake and suppresses obsolete messages. The test clock advances one job only. All displayed times use IST. The prototype places pickup at the scheduled end of the visit, with a 30-minute expiry window and a fixed Gate 2.

### Issues found during testing

- A visit cancellation could be interpreted as a pass revocation if the pass had just been discussed. Explicit appointment requests now return to the calendar.
- Escape in the helper dialog could close the assistant. It now closes just the helper dialog. Receipt refreshes also retain unsent captions.
- The helper page uses a URL fragment. The server never consumes a pass on GET. A separate POST with the matching helper PIN performs the one-time read.

### Reproduction

Use the isolated test database for scripted checks. Run the commands in [RUN.md](../RUN.md). To rerun the post-swap receipt scenario, use `.venv/bin/python -m tests.follow_demo`. Do not run separate suites against the same test cluster at once.

[Server regression tests](../evidence/phase7-backend.txt) · [Focused checks](../evidence/phase7-focused.txt)

Phase 8 remains paused until approved.
