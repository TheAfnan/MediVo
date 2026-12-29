# Phase 10A · Hospital finder and OPD planner

Open **Find a hospital** in the patient app or start a hands-free call. The finder covers nine selected branches in Jaipur, New Delhi, Chennai, Coimbatore and Madurai. Filter by city, type of care or locality, then check the source links and review date. Use **Published OPD registration times only** to see which counters support arrival planning.

## Try a call

Select the speech language, tap the mic once and wait for the response between turns.

| Language | Find a hospital | Check arrival | Change the plan |
| --- | --- | --- | --- |
| English | Find an eye hospital in Delhi | I will arrive on Saturday at ten AM | Saturday at eleven AM |
| Hindi | दिल्ली में आँखों का अस्पताल बताइए | शनिवार सुबह दस बजे | शनिवार सुबह ग्यारह बजे |
| Hinglish | Delhi mein eye hospital dikhao | Saturday subah das baje | Saturday subah gyarah baje |

The result is Guru Nanak Eye Centre. At 10 am on Saturday, the posted counter closing time is 60 minutes away. At 11 am the regular window has ended. The next regular window is Monday morning. Check the date and time shown, especially after a transcription error. Say **New request** before switching back to the demo appointment calendar.

## Source policy

The [directory](../../server/hospital_data.py) records the branch, address, enquiry number where available, source links, caveats and last review date. AIIMS New Delhi contact information was checked against the 28 December 2026 page copy. The next fetch returned HTTP 403. Other entries were checked on 29 December 2026. This is a curated snapshot, updated by review.

Only two pages explicitly supplied the registration hours used for calculations, all in IST.

- [Guru Nanak Eye Centre](https://gnec.delhi.gov.in/gnec/opd-services) lists Monday to Friday from 8:30 am to 11:30 am and Saturday from 8:30 am to 11 am. OPD closes on Sundays and gazetted holidays.
- [Maulana Azad Institute of Dental Sciences](https://maids.delhi.gov.in/maids/contact-us) lists Monday to Saturday from 8:30 am to 10:30 am. Sunday registration is unlisted.

The check includes the opening minute and treats arrival at closing as too late. The planner compares a proposed arrival with the weekly schedule. It has no live holiday feed, queue, doctor availability, travel time or admission guarantee. Hospital opening hours, emergency service hours and conflicting details never supply a registration window. The seven other listings direct the patient to official sources. A real hospital inquiry cannot create, modify or cancel an appointment in the demo.

## Maintenance and tests

Check both the address and the registration counter against official branch or government pages before changing a record. Keep the review date with the listing. Remove the window if a source becomes ambiguous. Regenerate the two OPD phrase archives after changing a spoken fact. Only public phrases enter these archives.

```sh
python -m deploy.portal.render_voices --opd
python -m pytest -q tests/test_hospitals.py tests/test_narration.py
npm run build -- --mode portal
PORTAL_URL=https://medivo-patient-portal.onrender.com node tests/hospital-browser.mjs
PORTAL_URL=https://medivo-patient-portal.onrender.com CHROMIUM_PATH=/path/to/google-chrome TEST_PART=opd node tests/call-mic.mjs
```

The call test supplies six synthetic WAVs to Chrome's virtual microphone. Chrome performs live recognition, which may send this synthetic audio to the browser's speech provider. Playback is accelerated to test repeated listen and reply cycles. This verifies the browser flow and does not measure human speech accuracy or response latency.
