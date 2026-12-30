# Medivo · Medicine meets voice

**Code Crude · GENISYS ’27 · PS 03 CareNavigator**

[Near me, voice and driving directions](docs/phases/near-me.md) · [Find care, compare and plan a visit](docs/phases/11-care.md) · [Lucknow hospitals and eye tests](docs/phases/10d-lucknow.md) · [Official booking portals](docs/phases/10c-booking.md) · [Hospital finder and OPD planner](docs/phases/10b-hospitals.md) · [Incoming calls and deployment](docs/phases/09b-incoming-calls.md) · [Judge walkthrough](docs/judge-walkthrough.md) · [Install and run](RUN.md) · [Phase 8 results](docs/phase-8-review.md) · [Architecture](docs/architecture.md)

Medivo helps a patient check official hospital listings and published OPD registration hours, find a clinic, plan around a bus departure and manage appointments in English, Hindi or Hinglish. The demonstration uses synthetic patients, a local calendar and a test SMS inbox. Human voice testing remains open.

The patient portal opens on **Find care**. Search across the listed cities, compare hospitals and save a personal arrival plan with a calendar reminder. **Demo clinic** holds the practice appointments. Bookings are confirmed directly by hospitals.

Try “Mujhe Lucknow mein eye test karwana hai, kaunsa hospital best hai?” Follow up with “Aliganj”, “Sarkari” or “Aur options”. Medivo matches published services and areas. It cannot compare clinical outcomes.

For a real visit, use **Find a hospital** or say “Book an appointment at AIIMS Delhi”. Check the hospital, say “Open portal” and complete the remaining steps with the provider. Only the hospital can confirm your booking. Keep OTPs on the official site or app.

The two previously missed clips now pass on the original audio. [Listen to the comparison](evidence/phase8-report.html) by downloading the report and opening it in a browser.

![Medivo dashboard showing the verified review and estimated journey](evidence/phase8-arrival.png)

## Try an incoming call

**India trial** · [Get a test number and connect your keypad phone](docs/phases/09b-india.md) · [Deploy the free Render trial](https://render.com/deploy?repo=https://github.com/TheAfnan/MediVo)

Check that your Exotel trial provides an incoming App URL before deployment. The dedicated demo uses synthetic data and self-contained, temporary storage.

For local testing, open [Meera’s practice line](http://127.0.0.1:3118/line?demo=meera) after starting the rehearsal. Use 1 for Hindi, 2 for English or 3 for Hinglish. Listen to directions with 5, or choose 1 and use the practice card to manage visits.

The [deployment guide](docs/phases/09b-incoming-calls.md) covers the separate Twilio gateway, clinic-issued phone PINs, Docker deployment and a real handset checklist. A working number and a public HTTPS host must be provisioned separately.

## Run a private rehearsal

Use a regular Linux x86-64 account, Python 3.12 and Node 22.12 or later. Work in a short path without spaces.

~~~sh
npm ci
npm run build
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m server.download_models
.venv/bin/python -m server --rehearsal --port 3118
~~~

Open [Meera’s account](http://127.0.0.1:3118/?demo=meera) and use **Talk to Medivo**. The demo runs locally after setup. Choose **New request** after a staff handoff. See [voice model licences](licenses/README.md) before redistribution.

The patient dashboard has no keypad simulation. The [local rehearsal](docs/phases/09a-keypad.md) remains available for testing the phone menus.

To try recovery, choose **Check appointment time** on a confirmed visit. Select **Pause call**, sign back in with a fresh code, then say the time in Hindi, English or Hinglish. The assistant checks the clinic’s saved time. Even two incorrect answers leave the booking intact.

Sign in as **Meera** in one browser profile and **Arjun** in another. Choose **Talk to Medivo**. Meera needs a morning review. Arjun prefers lunchtime. Each can ask to search in Hindi, English or Hinglish. After matching, each hears their own proposed time and decides separately. Check the calendars after one approval and again after both.

For appointment booking, sign in as **Riya** and say “Kal subah eye scan book kar do”. Check the offer and confirm in a second turn. Ask “Eye scan kahan hoga, aur kya laana hai?” for the check-in desk, room and instructions. The clinic, patient accounts and test inbox are fictional.

## The judge demonstration

> “Scan aur review ke baad, 12 baje ki bus milegi?”

Speak to Medivo in Hindi, Hinglish or English. See the 9:30 am scan and the 12:15 pm review. When the 11:00 am opening disappears, watch Medivo check the calendar again. Another patient prefers an afternoon visit. Two people approve separately. Meera gets 10:45 am, repeats the time back, shares one pickup view and schedules a reminder. The estimated arrival at the stop is 11:30 am.

Change the clinic delay or let the other patient decline. The outcome must change. The system must keep both original appointments when it cannot make a safe exchange.

## Project milestones

Open any phase for its scope, demo and pass conditions. Each phase builds on the previous one.

| Phase | What you can try at the end |
|---|---|
| [1 · Patient access and clinic data](docs/phases/01-foundation.md) | Sign in as Meera, verify a code, see the two visits and try opening them from a second account. |
| [2 · Voice, text and safe intake](docs/phases/02-voice.md) | Speak or type naturally. Hear a follow-up question when “12” could mean noon or midnight. |
| [3 · Agents, clinic search and instructions](docs/phases/03-agents.md) | Find a doctor and get clinic-approved preparation steps. Inspect which tools the agents used. |
| [4 · Booking, travel and replanning](docs/phases/04-booking.md) | Book, reschedule or cancel a visit, change the bus time and watch the planner recover from a lost slot. |
| [5 · Private appointment exchange](docs/phases/05-swaps.md) | Approve in two separate sessions, refuse a swap or change waitlist priority just before saving. |
| [6 · Call recovery and spoken verification](docs/phases/06-recovery.md) | Disconnect after saving, verify again and correct a misheard time without creating a second booking. |
| [7 · Reminders and one-use pickup](docs/phases/07-follow-up.md) | Check a scheduled message in the test inbox and open a helper pass exactly once. |
| [8 · Testing and competition release](docs/phases/08-release.md) | Run the full story, challenge the system with failure cases and reproduce the results from a clean setup. |
| [9A · Keypad phone](docs/phases/09a-keypad.md) | Hear appointments, book, move or cancel a visit and request staff help using the numeric keypad. |
| [9B · Incoming calls](docs/phases/09b-incoming-calls.md) | Use a phone keypad for clinic directions and verified visits. Rehearse the language and PIN prompts in the browser. |
| [10A and 10B · Hospital finder](docs/phases/10b-hospitals.md) | Search 18 locations and check published registration windows where available. |
| [10C · Booking portals](docs/phases/10c-booking.md) | Follow an official booking, request or registration route by voice or touch. |
| [10D · Lucknow](docs/phases/10d-lucknow.md) | Browse 102 local listings and narrow down seven providers that publish eye exam or refraction services. |
| [11 · Patient directory and planner](docs/phases/11-care.md) | Compare, save, call or get directions. Plan a visit, manage a checklist and export a calendar reminder. |

## Scope and safety

The assistant can use a browser microphone, an uploaded clip or editable text. It asks for confirmation before a calendar change, checks the saved visits afterward and lets patients opt in separately to reminders and pickup access. A private swap needs two independent approvals. Medical questions go to human review.

The clinic, patient identities, bus timetable and SMS transport use **fictional records and local test services**. A database queue schedules reminders into a test inbox. No paid API, live hospital connection or outgoing message is needed for the default demo. Connecting real phone numbers or hospital systems would require separate access and approval.

## Reference files

| File | Use it to |
|---|---|
| [Feature coverage](docs/coverage.md) | Check every PS 03 requirement and Medivo promise against a phase and a test. |
| [System design](docs/architecture.md) | Review the stack, permissions, failure handling and data flow. |
| [Acceptance tests](docs/acceptance.md) | Replay the 16 original checks, extra failure cases and the delay comparison. |
| [40-call voice trial](docs/voice-trial.md) | See the prompts, expected meanings and scoring method before testing. |
| [Release history](PROGRESS.md) | See what was approved, what passed and what is waiting. |

The source material is the GENISYS ’27 brief on pages 3–4 and 8–9, the final Medivo submission with speaker notes, and Medivo-Replan-Demo.html. The brief permits simulated integrations. The earlier simulation’s scores are only a baseline. The new build must earn its own results.