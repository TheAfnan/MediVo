# Medivo • The last bus home

**Code Crude · GENISYS ’27 · PS 03**

Meera has a 9:30 am eye scan and a 12:15 pm review. Her last bus leaves at noon. Can she keep both visits without taking another patient’s place?

## Set up the demonstration

Use the private preview for the single-patient tour. Run the rehearsal locally for the complete two-patient story. Its clinic calendar, PINs and staff controls are isolated from the private preview. All names, appointments and messages are fictional.

Extract the release ZIP under a short path without spaces. Use a non-root Linux x86-64 account with Python 3.12. Inside the medivo directory, install the locked dependencies and speech models once. If using a Git checkout, first run `npm ci` and `npm run build` with Node 22.12 or newer.

~~~sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m server.download_models
.venv/bin/python -m server.download_models --verify
.venv/bin/python -m server --rehearsal --port 3118
~~~

Open [Meera](http://127.0.0.1:3118/?demo=meera) in Chrome and [Arjun](http://127.0.0.1:3118/?demo=arjun) in another browser profile or Incognito window. Open [Staff](http://127.0.0.1:3118/staff) in a third tab. Use a separate terminal to read the local demo PINs. Keep them off the projector.

~~~sh
cat .rehearsal/staff-pin.txt
cat .rehearsal/inbox-pin.txt
cat .rehearsal/helper-kavya-pin.txt
~~~

Choose **Talk to Medivo**, allow microphone access, speak, stop, check the caption and send. Correct any misheard number before sending. The typed input uses the same booking service. Start a **New request** to switch tasks after a staff handoff.

## Demonstrate six decisions

1. **Plan around the bus.** In Meera’s window say “Scan aur review ke baad dopahar baarah baje ki bus milegi?” Give the ride time as “15 minutes”. Or type “My bus leaves at noon. It takes 15 minutes to reach the bus stop.” The current plan reaches the stop at 1 pm. An 11 am opening gives five minutes to spare after allowing for boarding.
2. **Lose the vacancy.** In Staff, select **Take the offered slot on confirmation**. Meera confirms the 11 am offer. Check that the opening has gone and her original visit is intact. Choose **Try a private swap** and then **Start matching**.
3. **Require two decisions.** Arjun asks “Swap my review for a noon slot” and starts matching. He sees 12:15 pm. Meera sees 10:45 am. Neither sees the other patient’s identity. Approve as Arjun first. Both calendars still hold their original times. Approve separately as Meera.
4. **Check the saved time.** Select **Pause call** and sign back in as MV-1042 through **Test inbox** with the local inbox PIN. The automated walkthrough also cuts the response immediately after saving. Say “12:15 PM”, then “subah paune gyarah”. Only the second answer matches. The scan stays at 9:30. Meera leaves Gate 2 at 11:15 and should reach the stop at 11:30, leaving 20 minutes beyond the boarding allowance.
5. **Share one pickup view.** Say “Give Kavya a pickup pass for my review”. Confirm separately. Choose **Try helper view** with the helper PIN. The first successful reveal shows Gate 2 and 11:15. A second attempt with the same pass is refused.
6. **Verify delivery.** Say “Remind me an hour before my review”. Confirm the masked destination and 9:45 am reminder. In Staff use **Run delivery**. Check Meera’s local test inbox. No message goes to a phone.

## Change the outcome

Stop the local rehearsal with Ctrl+C. These commands replace only the fictional rehearsal records. Reopen both patients in fresh windows.

~~~sh
.venv/bin/python -m server --rehearsal --reset-demo
.venv/bin/python -m server --rehearsal --port 3118
~~~

* **Refusal** — Repeat steps 1–3, but have Meera decline after Arjun approves. Confirm that the reviews remain at 12:15 and 10:45.
* **Delay** — Reset again. Select **30-minute clinic delay** before step 1. Neither alternative meets the boarding deadline. The original visits remain and staff receive the travel issue.

All times are IST. The arrival time is an estimate. Medivo handles administrative requests. Medical decisions require a qualified person.
