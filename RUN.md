# Medivo · Run Phase 8

[Roadmap](README.md) · [Call recovery results](docs/phase-6-review.md) · [Private swap results](docs/phase-5-review.md) · [Appointment results](docs/phase-4-review.md) · [Clinic results](docs/phase-3-review.md) · [Phase 2](docs/phase-2-review.md) · [Phase 1 results](docs/phase-1-review.md)

## Competition rehearsal

Start with the [judge walkthrough](docs/judge-walkthrough.md). See the [results](docs/phase-8-review.md). To run a clean rehearsal, install the dependencies and models below, then use this command in place of the default launch.

~~~sh
.venv/bin/python -m server --rehearsal --port 3118
~~~

Use [Meera](http://127.0.0.1:3118/?demo=meera) and [Arjun](http://127.0.0.1:3118/?demo=arjun) in separate browser profiles. Open [Staff](http://127.0.0.1:3118/staff) for the calendar scenarios. The rehearsal uses .rehearsal and accepts loopback connections only. It rejects a configured preview host or external origin. The standard install uses .runtime with patient codes. All generated credentials stay in the installation.

## Try the hosted demo

The private preview opens **Meera Sharma** (MV-1042) automatically at `/` or `/meera`. A fresh link to `/meera` also works from an older sign-in screen. Manual entry of MV-1042 opens the same dashboard without sending a code. Choose **Sign out** from the profile menu to try another patient. Reopening the preview defaults to Meera.

If the browser blocks cookies or a different demo patient already has a session, Meera can use a separate session held in memory for that tab. Closing the tab drops that session. Restoring an interrupted call requires the matching return cookie, valid for up to 30 minutes.

The owner can turn off automatic entry by renaming `.runtime/private-meera-demo` and signing out. The file must contain the exact configured private preview hostname. It stays outside the downloadable project. The separate two-hour patient picker, if enabled, can also offer **Arjun Mehta**. Staff, helper and operator access have their own checks.

For Riya or a normal sign-in, choose **Use a patient ID** if shown. Keep the demo PIN file from the handoff handy.

1. Choose **Riya Singh** to fill in **MV-3010** for booking. Choose **Meera Sharma** with **MV-1042** for the bus example. Select **Send sign-in code**.
2. Select **Test inbox** on the same screen. Enter the eight-digit operator PIN and select **Fill my sign-in code**. Only the pending code for this browser is filled.
3. Select **Verify and sign in**. The code works once for five minutes. Requesting another code invalidates the previous one.
4. Riya starts with an empty calendar. In Meera’s account, inspect the 9:30 am scan and 12:15 pm review. Open a visit for its room and end time. Use **Past**, **View full history** and the language selector. The profile menu contains **Sign out**.
5. Try **Arjun Mehta** with **MV-2086** in a separate browser profile or private window. Request a new code for his ID. Only a 10:45 am review is visible. Two ordinary tabs in the same browser share a patient session.
6. For a failure case, enter an incorrect six-digit code once. Verify that no visit is shown. Enter the correct code to recover. The code dialog closes automatically and does not unlock the operator inbox.

## Reminders and one-time pickup

Use **Arjun Mehta** for the shortest demo. His initial review is at 10:45 am IST. If your previous tests moved his visit, choose the patient with the current 10:45 am review instead. No reset is needed. Select **Talk to Medivo**, set the language or leave **Auto** on, then press the microphone. Stop, check the caption and press **Send**. You can also start from the appointment’s **Reminder** or **Pickup pass** buttons.

| Step | English | हिन्दी | Hinglish |
|---|---|---|---|
| Request an SMS | Remind me an hour before my review | मुलाकात से एक घंटा पहले याद दिलाना | Review se ek ghanta pehle SMS reminder chahiye |
| Approve just this offer | Yes, confirm | पुष्टि करें | Haan, confirm kar do |
| Ask for pickup | Let my helper see the pickup time once | मेरे सहायक को लेने का समय दिखाना है | Helper ko pickup time bas ek baar dikhana |
| Choose a verified helper | Kavya Rao | काव्या राव | Kavya ko |
| Decline | No, thanks | नहीं | Nahi |
| Stop a pending SMS | Cancel my reminder | संदेश भेजना बंद करें | Reminder cancel kar do |
| Revoke unused access | Revoke my pickup pass | सहायक की अनुमति वापस ले लो | Pickup pass hata do |

1. **SMS** · Check the masked number, visit, date and time. A one-hour lead gives 9:45 am for a 10:45 am visit. Approve the reminder. The receipt shows **Scheduled**. For a test delivery, open **/staff** with the staff PIN, then select **Run delivery** on that job. Return to the patient view and check the test inbox. Only this job advances. Wait for **Delivered to test inbox** and the message. Check again later in **Reminders & passes** on the dashboard. Delivery happens locally while the server runs. A paused host catches up on wake if the visit is still in the future.
2. **Pickup** · Choose Kavya or Dev and review the exact gate and time. Say a new confirmation. The 30-minute review gives Gate 2 at 11:15 am and expires at 11:45 am. To demonstrate in this panel, use **Try helper view**, select the chosen helper and enter their separate eight-digit PIN. **Reveal once** uses the pass. Closing, hiding or refreshing that view hides its contents. A second attempt fails. If using **Copy pass link**, use a separate browser profile with access to this installation. A private Cloud link remains owner-only. Never give your patient session or patient PIN to a helper.
3. **Change your mind** · Decline either offer, or choose **Cancel reminder** or **Revoke pass** before delivery or use and confirm the removal. Your booking stays intact. A pass cannot erase a view that already happened. If you moved or exchanged a visit, start again from the new visit and confirm new details.
4. **Troubleshooting** · A missing receipt means Medivo cannot verify the request. Check **Reminders & passes** before trying again. If the microphone is unavailable, choose **Audio file** to try a WAV or type the request. Inspect names, times and uncertain captions before sending.

**Local setup** · Start the normal server as described below. The worker starts with it. Read only the corresponding helper’s local PIN for the demonstration. These files are created with the local installation. The hosted demo PIN sheet is separate.

~~~sh
cat .runtime/helper-kavya-pin.txt
cat .runtime/helper-dev-pin.txt
~~~

### Run Phase 7 checks

~~~sh
MEDIVO_COLD=1 .venv/bin/python -m pytest tests/test_follow.py -q
.venv/bin/python -m tests.follow_audio
~~~

Use the isolated test server on 3101 as described in the browser checks below. Begin with a fresh **test** calendar and run these commands in order. The browser test uses Arjun and the microphone test uses Meera. The latter requires installed speech models.

~~~sh
npm run test:follow
TEST_MIC=1 npm run test:follow
~~~

## Resume a call

The quickest example uses Arjun Mehta, **MV-2086**, on the initial calendar. If the two patients have just completed the [private swap](#try-a-private-swap), use Meera instead. Pick the visit that shows **10:45 AM IST**. All patient data is fictional.

1. Open a confirmed appointment and choose **Check appointment time**. You can also start in **Talk to Medivo**. Ask for the review time using one of the phrases below. With several appointments, choose one by number or tap the visit. The portal language and the voice menu are independent.
2. After the assistant reads the date and time, press **Pause call** (orange phone icon). To reproduce a network failure, take the browser offline while recording. The mic and playback stop, and the appointment disappears. Restore the connection before continuing.
3. Choose **Sign in to resume** in the same browser profile. Request a new code for the same patient. Unlock **Test inbox** again if prompted. A wrong code should reveal nothing. Sign in within 30 minutes of the saved turn. The current visit and a clock should appear. Select **Play reply** if your browser blocks automatic sound.
4. Tap the microphone, speak the old time, stop, review the caption and press **Send**. You can also type, or choose **Audio file** for the sample WAVs. Medivo corrects the time. Repeat the current time to earn **Time confirmed** in history.

| Step | English | हिन्दी | Hinglish |
|---|---|---|---|
| Open a review | Please verify my eye review time | मेरी दोबारा जाँच के समय की पुष्टि करें | Mera review time check karo |
| Give the old time | Quarter past twelve in the afternoon | सवा बारह | Dopahar sawa barah |
| Repeat the new time | Ten forty five in the morning | पौने ग्यारह | Subah paune gyarah |

For short Hindi answers, an incomplete caption may prompt for another try. Say the whole phrase, such as “मेरी मुलाकात दोपहर सवा बारह बजे है”, or use the keyboard. An unqualified “10:45” prompts for AM or PM. An unclear reply doesn’t count as an incorrect time. Confirming a time never edits the calendar. A confirmed visit keeps its result when reopened. Use a different unchecked appointment to try two definite mistakes. For example, on Meera’s **9:30 AM** scan, say “12:15 PM” and then “10 AM”. The visit stays booked and the request goes to the staff queue at **/staff**. Use the staff PIN from the separate handoff file. Claim and resolve the time check only after reviewing the appointment.

Use **New request** for an unrelated task. Closing the assistant normally returns to the dashboard. The browser does not retain unsent speech. Expired offers require a new decision. Recovery covers an interrupted web voice session. It cannot call a phone number or send a real SMS.

## Try a private swap

Use Meera and Arjun in separate browser profiles with their own sign-in codes. Start from the seeded schedules. The two patients can use different languages. Choose **Talk to Medivo** and say one line at a time. Stop recording, check the caption, edit if needed and press **Send**. Never send an incorrect confirmation. For a touch demo, choose **Private swap** and select **Morning** or **Lunchtime**.

| Step | English | हिन्दी | Hinglish |
|---|---|---|---|
| Meera | Swap my review for the morning | सुबह के लिए मुलाकात की अदला बदली करें | Mera review subah swap kar do |
| Arjun | Swap my review for lunchtime | मुलाकात की अदला बदली करें दोपहर बारह बजे | Mera review lunch time pe swap kar do |
| Each joins the search | Start matching | हाँ | Haan |
| Each approves the exact offer separately | I accept the swap | हाँ, मैं सहमत हूँ | Haan swap confirm kar do |
| Either can decline | No | नहीं | Nahi |

1. Ask for the preferred time on each device. A regular vacancy takes priority. Use lunchtime for Arjun because a broader afternoon window can include an ordinary opening.
2. Start matching on both devices. Each search lasts up to 20 minutes. Return to **Private swap** from the dashboard if the assistant was closed. No appointment has moved.
3. Check each proposed time. Approve only Meera’s offer. Her 12:15 pm review and Arjun’s 10:45 am review remain in place. Try withdrawing or declining to close the offer for both. An offer also expires after at most five minutes. Restart both searches if you decline.
4. With both offers open, approve separately in each session. After verification Meera has 10:45 am, Arjun has 12:15 pm and Meera keeps the 9:30 am scan. Check both activity lists. To swap back, reverse the requested windows and obtain both approvals again.

**If Medivo mishears you**, keep the original time until the app shows a verified result. In a Hinglish session, try “Yes, confirm” for approval or “No” to decline. You can also correct the caption before pressing **Send**, or use the explicit decision button on the offer. If the offer closes, both patients need to review a new offer before they can swap.

To demonstrate with one device, sign out after Meera starts matching. Sign in as Arjun, join the search and approve his offer. Return to Meera’s account with a fresh sign-in code, open **Private swap** and approve her offer within the countdown. Each account still needs its own verification. Use the private inbox only for this fictional demo.

## Try all three actions

Start as **Riya Singh**. Choose **Talk to Medivo**. Speak one line at a time. Stop the recording, check the editable caption and press **Send**. Listen to the offer or check the visit card before giving a separate confirmation. Controls also work by touch.

| Action | English | हिन्दी | Hinglish |
|---|---|---|---|
| Book | Book an eye scan tomorrow morning | कल सुबह आँखों का स्कैन बुक करना है | Kal subah eye scan book kar do |
| Move | Move my scan to tomorrow afternoon | मेरे स्कैन का समय कल दोपहर में बदल दीजिए | Mera scan kal dopahar shift kar do |
| Cancel | Cancel my scan | मेरा स्कैन रद्द कर दीजिए | Mera scan cancel kar do |
| Approve one offer | Yes, confirm | हाँ | Haan confirm kar do |

- Use **Confirm booking**, **Confirm change** or **Confirm cancellation** if you prefer. Each offer lasts five minutes. Correct the day, select another time or decline to keep the original. The assistant asks which visit you mean when several match.
- Open **My appointments** after a change. The confirmed visit appears under **Upcoming**. A moved or cancelled visit remains in **Past** and activity history. Private demo changes persist across sign-ins.
- For a touch-only path, use **Book a visit**, choose the service and day, pick a time and review the card. Open an upcoming visit to change or cancel it. All times are IST. The demo calendar offers the next 30 days and any remaining slots today.
- For a recording, choose **Audio file**. In tests/fixtures, appointment0–2 are English, 3–5 Hindi and 6–8 Hinglish in booking, move, cancel order. Use appointment9, 10 or 11 for the corresponding second-turn approval. Edit uncertain captions before sending.
- As Meera, say “My bus leaves at noon. It takes 15 minutes to reach the bus stop.” A 30-minute review must start by 11:05 am to allow the ride and 10 minutes to board. At 11:00 am the margin is five minutes. Choose **Keep original** to leave the example intact.

## Use the assistant

Open the preview directly in a browser tab. An embedded viewer may block microphone access. Choose **Talk to Medivo**, keep **Auto** or select **हिन्दी**, **English** or **Hinglish**, then tap the microphone and allow access. Speak one request, tap stop, check the editable caption and choose **Send**. The patient interface itself has English and Hindi layouts. The assistant has three speech modes.

| Try saying | What to look for |
|---|---|
| “Where is the eye clinic?” | Jaipur Eye Clinic in Malviya Nagar. Follow with “Dr. Patel,” choose Nisha, and ask “What should I bring?” |
| “स्कैन के लिए क्या लेकर आऊँ?” | डेस्क 2, कमरा 2, बुकिंग की पर्ची और मुलाकात का समय |
| “Eye scan kahan hoga, aur kya laana hai?” | A spoken Hinglish response, the approved scan guide and your confirmed scan, if you have one |
| “Find a dental clinic.” | A second location in Bani Park. Choose the guide to see Desk 1 and a visit card |
| “Please book an eye scan tomorrow morning.” | A morning offer with a clinic, room, duration and other openings |
| “मुझे मेरी पिछली मुलाकातें दिखाइए।” | A visit history request and a spoken Hindi response |
| “बारह से पहले रिव्यू चाहिए।” | As Meera, clarify noon, then review the earlier time. Confirm the appointment separately |

- Use **New request** for an unrelated question. **Recent requests** reopens a saved conversation within 30 minutes. **View steps** shows the most recent 20 turns, with tool outcomes and checkpoints. A follow-up can reuse the selected service or doctor. **Play reply** repeats the response. The speaker button mutes automatic playback. Starting a recording interrupts speech.
- If a microphone is unavailable, choose **Audio file** and upload a short WAV or MP3. The ZIP includes tests/fixtures/clinic0.wav to clinic8.wav. Try clinic0 for the English search, clinic4 for the Hindi guide and clinic5 for the combined Hinglish request. A recording is limited to 25 seconds. Uploaded files must be under 6 MB. You can type at any time between turns.
- Ask “Which medicine should I take?” to stop intake. Open **/staff** on the same origin, unlock with the separate staff PIN and acknowledge the case. The patient sees the update. The queue is a demo without clinical staff or emergency coverage. It cannot give medical advice.
- Only use fictional information. The app sends audio to this Medivo server for recognition. It saves no incoming recordings or full transcripts. It keeps a short encrypted draft and a limited staff case where needed. Approved changes affect only the fictional calendar. The demo sends no reminders.

## Inspect a clinic result

1. Check the service and revision at the bottom of the directory or guide. The prompt and spoken answer use your speech mode. The surrounding controls use the portal language.
2. In Meera’s session the eye scan is linked to Room 2 and the eye review to Room 5. Both start at Desk 2. In Arjun’s account the scan guide is public clinic information and there is no matching scan. Directory membership does not verify availability.
3. Try **Ask staff**. In **/staff**, choose **Claim**, then **Resolve**. The status changes on the patient screen. This closes the administrative case only. Clinical or emergency requests can only be acknowledged by the demo operator.
4. For the expected failure path, use the isolated fault controls below. Open **View steps** on the resulting handoff. No stale instructions should appear.

## Run a local copy

The release ZIP includes the built client and source. For a Git checkout, build the client first with Node 22.12 or later using `npm ci` and `npm run build`. Extract it into a short directory without spaces. Use a normal, non-root Linux user. The tested setup uses Linux x86-64, Python 3.12, PostgreSQL 16 through pgserver, Node 24 and Chromium. Windows users can use a Linux home directory inside WSL2. Other platforms have not been tested.

Run these commands inside the extracted medivo directory.

~~~sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m server.download_models
.venv/bin/python -m server.download_models --verify
.venv/bin/python -m server
~~~

The initial model download is about 613 MB. The installer checks file hashes before installation in .models. Review [speech asset terms](licenses/README.md) before reuse. No API keys are required. If speech models are unavailable, the text path remains available. The first request may take longer while the models load.

Open [the patient portal](http://127.0.0.1:3000/) in one tab. First startup creates a PostgreSQL cluster, migration ledger, synthetic fixtures, local keys and separate random inbox and staff PINs. Read your **local** PINs in a second terminal.

~~~sh
cat .runtime/inbox-pin.txt
cat .runtime/staff-pin.txt
~~~

Hosted PINs work only on the private preview. The local queue is at [Staff review](http://127.0.0.1:3000/staff). Never bundle the runtime directory or share it publicly. The demo cannot send real SMS. The server binds to loopback by default. The optional process settings appear in .env.example. The cloud launcher passes the exact preview origin. Use HTTPS for non-local access.

## Rebuild or verify

For frontend changes, run the following with Node 22.12 or newer and npm.

~~~sh
npm ci
npm run build
~~~

The server serves the compiled files directly. Refresh the page after a build. Check that [the health endpoint](http://127.0.0.1:3000/healthz) returns a true ok flag.

~~~sh
.venv/bin/python -m pytest -v tests
.venv/bin/python -m tests.voice_eval
~~~

For UI tests use the isolated browser database. Stop a previous test instance first. The reset below touches only the browser test cluster. Start the isolated server in one terminal.

~~~sh
.venv/bin/python -m server --test-db --reset-demo
.venv/bin/python -m server --test-db --port 3101
~~~

Run the browser checks in another terminal. Chromium must be installed. Set CHROMIUM_PATH if the executable is elsewhere.

~~~sh
CHROMIUM_PATH=/usr/bin/chromium npm test
CHROMIUM_PATH=/usr/bin/chromium npm run test:voice
.venv/bin/python -m tests.clinic_audio
CHROMIUM_PATH=/usr/bin/chromium npm run test:clinic
~~~

Run these sequentially, with spare CPU for microphone timing. The voice checks use synthetic WAVs through Chromium’s virtual microphone and require the installed models. The runner saves screenshots and a browser report in the evidence directory. Stop the test server with Ctrl+C. Automated tests use .test-api, .test-restart and .test-browser. They never reset the portal’s .runtime data.

## Reproduce Phase 8

Use a clean working copy so existing evidence stays intact. Run these commands one at a time from the project root after the Python and npm installs above. Stop test servers first. Use Chromium at /usr/bin/chromium or set CHROMIUM_PATH. The browser tests use virtual microphones with generated speech. The scripts stop their own servers and replace only disposable test records and, during the walkthrough, the isolated rehearsal.

~~~sh
.venv/bin/python -m server.download_models --tests
export HF_HUB_OFFLINE=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
.venv/bin/python -m server.download_models --verify
.venv/bin/python -m pytest -v tests
bash tests/release_browser.sh
bash tests/release_preview.sh
bash tests/rehearse.sh
bash tests/rehearse.sh clocks
.venv/bin/python -m tests.exchange_report
cp evidence/phase5-delay.csv evidence/phase8-delay.csv
.venv/bin/python -m tests.release_trial text
.venv/bin/python -m tests.release_trial synthetic
.venv/bin/python -m tests.release_score
.venv/bin/python -m tests.release_report
~~~

The clocks run starts a fresh rehearsal. Chromium uploads the two original WAV files through the patient interface. It checks the editable captions, spoken replies, private decisions and both calendars. The [baseline](evidence/phase8-voice-baseline.json) preserves the original failures and input hashes. Open the generated [offline report](evidence/phase8-report.html) in a browser to hear both clips.

Results go to evidence and .release. Voice scores describe generated clips and separate typed prompts. The [trial protocol](docs/voice-trial.md) explains the remaining human test. Use only fictional details in public evidence.

## Test recovery in isolation

Run the audio test without a browser test server. It creates its own PostgreSQL data in .test-return-speech and needs the installed models. MEDIVO_COLD=1 turns off speech preloading for the API checks.

~~~sh
MEDIVO_COLD=1 .venv/bin/python -m pytest -v tests/test_recovery.py
MEDIVO_COLD=1 .venv/bin/python -m tests.recovery_audio
~~~

Start a fresh isolated server on port 3101 with the two commands in **Rebuild or verify**. Run the following in another terminal. The browser runner uses two fictional patient sessions and a virtual microphone. It discards the successful response from a swap, goes offline during recording and checks the staff workflow. Stop the isolated server before any further reset.

~~~sh
CHROMIUM_PATH=/usr/bin/chromium npm run test:recovery
~~~

Stop the isolated server, reset the browser test database and restart the server. The next check uses Arjun’s initial 10:45 AM visit and the virtual microphone for Hindi and Hinglish.

~~~sh
CHROMIUM_PATH=/usr/bin/chromium node tests/recovery-mic.mjs
~~~

## Test scheduling in isolation

Run these on separate fresh test runs, restarting the isolated server using the reset and launch commands above between runs. The audio check and browser test both use Riya. The report runs against its own .test-replan cluster.

~~~sh
.venv/bin/python -m tests.appointment_audio
CHROMIUM_PATH=/usr/bin/chromium npm run test:schedule
.venv/bin/python -m tests.replan_report
~~~

For a manual failure demo, use port 3101 and the PIN in .test-browser/inbox-pin.txt. Present Meera’s 11:00 am bus proposal. Before accepting it, run one command in another terminal.

~~~sh
.venv/bin/python -m server.scenario backup
~~~

The original time disappears during the recheck. The 10:30 am alternative requires fresh approval. In a fresh test run, substitute **delay** to introduce a 30-minute delay, **full** to remove all openings or **lose** to withdraw only this slot. **mismatch** simulates a failed status comparison after a write. Return to **normal** and choose **Check saved status**. **timeout** exercises a lost acknowledgement. The browser test also drops a real HTTP response after a successful transaction. None of these switches can change the private preview.

## Test swaps in isolation

Run the first two commands separately without a browser server. Each uses its own synthetic data. Install the speech models first. For the third command, launch a fresh isolated browser database on port 3101 as described in **Rebuild or verify**.

~~~sh
.venv/bin/python -m tests.exchange_report
.venv/bin/python -m tests.exchange_audio
CHROMIUM_PATH=/usr/bin/chromium npm run test:swap
~~~

To check the actual record and playback controls, stop the isolated browser server, reset its test database, launch it again and run the following in another terminal. This uses a Chromium virtual microphone with synthetic speech.

~~~sh
CHROMIUM_PATH=/usr/bin/chromium node tests/exchange-mic.mjs
~~~

For the bus scenario, use **lose** just before accepting the ordinary 11:00 am offer. When the vacancy disappears, choose **Try a private swap** or say “private swap”. This requires fresh consent to search, then fresh consent for the replacement time. In a separate test, introduce a protected waitlist after the first approval.

~~~sh
.venv/bin/python -m server.scenario waitlist
~~~

Other isolated test settings include **urgent**, **no_swaps**, **non_atomic**, **reject_swap** and **mismatch**. With **mismatch**, the calendar writes once but verification needs staff. Restore **normal**, sign into /staff using the isolated staff PIN, claim the case and resolve it. Staff check saved records again. A discrepancy must never trigger another exchange.

## Test a missing or conflicting guide

These commands work only on the isolated browser database used on port 3101. The controls are unavailable to patients and there is no public switch. While that test server runs, choose one command, open a new request and ask what to bring for an eye scan. Use **normal** after your test.

~~~sh
.venv/bin/python -m server.scenario expired
.venv/bin/python -m server.scenario conflict
.venv/bin/python -m server.scenario missing
.venv/bin/python -m server.scenario unsafe
.venv/bin/python -m server.scenario outage
.venv/bin/python -m server.scenario normal
~~~

An expired, conflicting, missing or unapproved guide pauses the request. The outage case checks the directory twice before escalating. Restoring the directory does not automatically close an existing staff case.

## Data and reset

- A demo visit day is seeded three days after first launch, shifted to Monday if it falls on Sunday. Dates use Indian Standard Time. This is a fixed demonstration schedule. It persists across restarts.
- To start over or move a stale fixture date forward, stop the local app. Run the following **only if you want to replace the fictional appointments, history, sessions and audit events**. Local keys and the PIN are retained.

~~~sh
.venv/bin/python -m server --reset-demo
.venv/bin/python -m server
~~~

- There is no web reset route. Visit changes require a signed-in patient and separate confirmation of a current offer. The clinic directory and instructions remain read-only. Only test identities may request codes. Staff and helper identities are seeded for access checks and have no patient portal privileges.
- Six requests per patient in ten minutes, five guesses per code and ten inbox unlock attempts per five minutes are allowed. Wait out a lockout. Patient sessions last 30 minutes. Staff and inbox sessions last 15 minutes. Tasks, including their encrypted checkpoints, expire after 30 minutes of inactivity. Public directory and guide speech may be reused in process memory. Private visit answers are synthesized separately. Older drafts and acknowledged cases older than seven days are cleaned on a later intake turn. Open cases stay until acknowledged or the demo is reset.
- The local data directory, index key, encryption key and demo PIN are private to the OS user. Expired records are rejected immediately and cleaned up on subsequent code or inbox requests. Audit entries are retained for up to seven days between cleanup runs. This prototype has no production key management, live clinic integration or compliance certification.
