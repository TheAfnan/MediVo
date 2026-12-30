# Phase 11 · Find care and plan a visit

The patient website opens on **Find care**. Lucknow is the initial city, based on the current prototype brief. Change it in the heading to search other listed cities. City selection is independent of GPS. [Near me](near-me.md) can request a one-time location fix to rank nearby hospitals by distance. The app does not rank clinical quality or promise live availability.

## Patient flow

1. Search a name, area or service. Try “eye test”. Narrow by area, provider type or booking link. Each provider has a source link in **View details**. Insurer listings require independent confirmation.
2. Select two or three hospitals to compare. Bookmark hospitals in **Saved**. **Call** opens the phone dialler. **Directions** shares the listed destination with Google Maps on tap. Confirm the destination before setting out. **Copy details** copies public hospital information only.
3. For an appointment, open the provider or ORS link in **View details**. Only the provider can confirm it. Complete identity checks there.
4. Use **Plan visit** to record a planned arrival in Indian Standard Time. The **Visit plans** tab supports one editable plan per hospital. Tick off registration, documents and travel. **Add to calendar** downloads a private, tentative calendar event. Import it into a calendar that supports reminders and allow notifications there. A calendar copy is independent. Update or delete the imported event separately if the plan changes.
5. **Demo clinic** keeps the practice appointments, exchange, test SMS and pickup pass flows together. Demo actions cannot change a hospital’s records.

## Voice follow-ups

Ask for an eye test in Lucknow. Try each of the following with the results on screen.

- “Compare the first two hospitals”, “पहले दो की तुलना करो”, “Pehle do compare karo”.
- “Save the second hospital”, “दूसरा अस्पताल सहेजें”, “Doosra hospital save karo”.
- After selecting one hospital, try “Plan my visit”, “योजना बनाओ”, “Visit plan karo”, “रास्ता दिखाओ” or “Directions dikhao”. Complete the date, time and reminder on screen. Tap the directions link to leave Medivo.

Voice compares the first two matches. If a choice is ambiguous, Medivo asks for an option. Unclear save commands require a separate answer. A restored conversation never automatically replays a bookmark action.

## Storage and tests

The patient portal stores only facility references and personal visit settings in browser storage scoped to the demo profile. They can reveal a healthcare preference. Anyone using the same browser profile can view these details. Remove them on shared devices. The private rehearsal uses session storage. If storage is blocked, only the open page retains changes. The portal fetches a read-only directory via the signed-in session. The appointment ledger stays separate.

Use a test instance and synthetic data. Set PORTAL_URL to the HTTPS portal and CHROMIUM_PATH to a Chrome executable. The calendar test verifies the exported time, reminder and privacy fields without installing anything in a personal calendar.

~~~sh
.venv/bin/python -m pytest -q tests/test_care.py tests/test_lucknow.py tests/test_hospitals.py tests/test_booking_portals.py tests/test_public_portal.py tests/test_narration.py
node tests/care-browser.mjs
node tests/hospital-browser.mjs
TEST_PART=care node tests/call-mic.mjs
~~~
