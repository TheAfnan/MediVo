# Phase 10B · More hospitals and OPD hours

Open **Find a hospital** or tap **Talk to Medivo** once in the web app. The directory now covers 18 selected facilities in 14 cities. Eleven have published registration times. Ten support arrival calculations. SSKM requires a department check. The other seven list contacts or links without estimating registration hours.

## New sources

Reviewed on 29 December 2026. All times below use a 24-hour clock in India Standard Time. Each facility links to its sources from the patient view. See [the catalogue](../../server/hospital_data.py) for individual addresses, numbers and review dates. The [earlier directory](10a-hospitals.md) describes the original nine entries.

| Hospital and official source | Monday–Friday | Saturday | Scope |
| --- | --- | --- | --- |
| [AIIMS Rishikesh](https://aiimsrishikesh.edu.in/a1_1/?page_id=286) | 08:00–11:30 | 08:00–11:30 | OPD patient registration |
| [AIIMS Bilaspur, Himachal Pradesh](https://www.aiimsbilaspur.edu.in/patient-services/opd/opd-registration) | 08:00–12:00 | 08:00–11:00 | General OPD. Check [clinic days](https://www.aiimsbilaspur.edu.in/patient-services/opd/opd-details) separately. |
| [GMCH Sector 32, Chandigarh](https://gmch.gov.in/public-forum/citizen-charter) | 08:00–11:00 | 08:00–11:00 | From 15 May through 14 July the registration window is 07:00–10:00. |
| [AIIMS Deoghar](https://www.aiimsdeoghar.edu.in/hospital/opd) | 08:30–14:00 | 08:30–12:00 | Check the linked department roster for exceptions. |
| [AIIMS Mangalagiri](https://www.aiimsmangalagiri.edu.in/hospital-services/) | 08:00–11:30 | 08:00–10:30 | General OPD. Specialty clinics have separate registration from 13:00 to 14:00 on weekdays. |
| [NEIGRIHMS Shillong](https://neigrihms.gov.in/citizencharter.html) | 08:30–14:00 | 08:30–11:00 | On-site manual registration |
| [LGB Regional Institute of Mental Health, Tezpur](https://www.lgbrimh.gov.in/opd.html) | 07:00–14:00 | 07:00–14:00 | Closed on 26 January, 15 August and 2 October. |
| [All India Institute of Ayurveda, Dhargal, Goa](https://aiiagoa.org/out-patient-department-opd-charges/) | 08:30–12:30 and 14:30–16:30 | 08:30–12:30 | Weekday tokens run 08:00–12:00 and 14:00–16:00. The Saturday token end time is ambiguous on the source page. Call the hospital to confirm. |
| [SSKM Hospital, Kolkata](https://ipgmer.gov.in/citizenscharter) | Confirm clinic day | Confirm clinic day | The charter lists a general registration counter from 09:00 to 14:00. Check the [department roster](https://ipgmer.gov.in/opd-schedule). |

The planner checks the registration counter for the entered arrival, including opening and excluding closing. On days with multiple shifts, a later shift on the same day is considered first. The next regular date accounts for the selected hospital’s published exceptions. Holiday changes, queues, live tokens, specific clinicians and admission are outside this calculation. Appointments in the Medivo calendar remain fictional. The finder never makes a real reservation.

## Try the voice assistant

Choose a speech language and wait for each reply before the next turn.

- English — “Find a hospital in Chandigarh.” Choose GMCH Sector 32. Then “I will arrive on Saturday at ten AM.” Check whether the date falls in summer hours.
- Hindi — “ऋषिकेश में एम्स का समय बताइए।” Then “शनिवार सुबह दस बजे।” The counter has 90 minutes left at that time.
- Hinglish — “Goa mein Ayurveda hospital dikhao.” Then “Monday dopahar 12:15 baje.” The first token window has ended. The next registration shift starts at 14:30.
- Say “AIIMS” without a city to hear a branch question. Try “Bilaspur” and then “Saturday at eleven AM” to test the closing boundary.

## Verification and updates

Check official registration text, department scope, exceptions, address and contact purpose before updating a listing. Avoid importing consultation times into the registration calculator. Only retain a time and a link to the roster when weekdays are uncertain. Regenerate both supplemental speech archives after changing any spoken facts.

```sh
python -m deploy.portal.render_voices --opd
python -m pytest -q tests/test_hospitals.py tests/test_public_portal.py tests/test_narration.py
npm run build -- --mode portal
export PORTAL_URL=https://medivo-patient-portal.onrender.com
export CHROMIUM_PATH=/path/to/google-chrome
node tests/hospital-browser.mjs
TEST_PART=cities node tests/call-mic.mjs
```

The live dictation test uses Chrome recognition with synthetic microphone input. Chrome may send the synthetic speech to its recognition provider. Playback is accelerated during tests. This does not measure human recognition accuracy or end-to-end latency.
