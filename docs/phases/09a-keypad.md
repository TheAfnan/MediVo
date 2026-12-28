# Phase 9A · Keypad phone simulator

The phone and the patient portal use the same signed-in account and clinic database. No microphone or typing is required. This is a browser simulation of a voice menu. It does not connect a telephone network, send a text or place a real call.

## Try it

1. Follow the [private rehearsal setup](../../README.md). With the rehearsal running on port 3118, open [Meera’s phone](http://127.0.0.1:3118/phone?demo=meera) or choose **Try the keypad phone** on the dashboard.
2. Press the green handset. Use the on-screen keys, numbered captions or keyboard.
3. Press **2** then **1** to hear the first confirmed visit, the clinic, desk, room and what to bring. Use **\*** twice for the main menu.
4. Press **1** then **4** for a dental visit. Select a day and time. Check the readback. **#** submits the displayed change, **1** declines it. Return to the dashboard to check the calendar.
5. Try **3** to move a visit and **4** to cancel one. Each requires another explicit confirmation. **5** gives clinic directions without a booking.
6. **0** then **#** sends a request to demo staff. **8** cycles through English, Hindi and Hinglish from the main menu. **9** repeats the prompt. **6** and **7** page through longer lists. Press the red key or Escape to end.

## Scope and safeguards

- The browser sends one digit, a call ID and a sequence number. The server binds each call to one authenticated patient session, serializes input and expires it after ten minutes. Only the current prompt can be synthesized.
- Visits come from the clinic calendar. The existing scheduling engine owns conflict detection, version checks, consent, writes and receipt verification. If a time disappears, the caller must review a fresh choice. A call interruption after pressing # may occur after a commit. Check upcoming visits before retrying.
- Phone menus live in memory on one server process. A restart ends the call. The saved calendar remains in PostgreSQL. This phase does not add a telephone identity system.
- Audio uses the existing local Piper voices. Download models following the setup instructions. If audio is unavailable, captions and keys still work.

## Verification

Run these commands from the repository root with the existing dependencies and Chromium installed. The browser runner resets only its disposable test database. Set CHROMIUM_PATH if your Chromium binary is elsewhere.

~~~sh
npm run build
.venv/bin/python -m pytest -q tests/test_phone.py tests/test_scheduling.py tests/test_portal.py
bash tests/release_browser.sh phone-browser
PHONE_AUDIO=1 bash tests/release_browser.sh phone-browser
~~~

The audio pass requires the local voice models. Screenshots and browser logs go under the ignored .release directory.
