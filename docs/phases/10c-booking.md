# Phase 10C · Official appointment portals

Select **Find a hospital** and choose a branch. The action above registration hours shows where you will go and what you can do there. In a hands-free call, name the hospital first. Listen for the branch and the service before asking Medivo to open it.

| Language | Ask | Then say |
| --- | --- | --- |
| Hindi | ऋषिकेश में एम्स का अपॉइंटमेंट बुक करो | पोर्टल खोलो |
| English | Book an appointment at GMCH Chandigarh | Open the portal |
| Hinglish | Delhi AIIMS ka appointment book karo | Portal open karo |

If there are multiple matches, pick a city or branch first. “No”, “मत खोलो” or “portal mat kholo” leaves the site closed. If speech recognition fails, tap the displayed link.

## Official routes checked 29 December 2026

On the [government ORS appointment page](https://ors.gov.in/orsportal/selectAppointment), select the group below, then the institution. Choose the mode, appointment type, department and available date. Complete registration and check for hospital confirmation. Availability can change.

| ORS group | Hospital shown on ORS |
| --- | --- |
| AIIMS | New Delhi, Deoghar, Mangalagiri AP or Rishikesh |
| Chandigarh | Government Medical College and Hospital Sector-32 |
| Delhi | Guru Nanak Eye Centre or Maulana Azad Institute of Dental Sciences |
| Assam | LGB Regional Institute of Mental Health |
| Meghalaya | NEIGRIHMS, Shillong |

Other options depend on the service the hospital actually offers.

- [Manipal Jaipur](https://www.manipalhospitals.com/jaipur/doctors-list/) lets you choose a doctor and see appointment options.
- [AIIMS Bilaspur](https://www.aiimsbilaspur.edu.in/aiims-bilaspur-swasthya-mobile-app) provides Swasthya for booking.
- Centre for Sight in [Malviya Nagar](https://www.centreforsight.net/eye-hospitals-in-india/jaipur/jaipur-malviya-nagar) and [Vaishali Nagar](https://www.centreforsight.net/eye-hospitals-in-india/jaipur/vaishali-nagar) accepts requests. Wait for confirmation from the branch.
- Aravind in Chennai, Coimbatore and Madurai offers [Dhrishti](https://aravind.org/patient-care-app/) for new patient pre-registration. This step does not reserve a time.
- For SSKM, check the [West Bengal OPD ticket service](https://onlinehmis.wbhealth.gov.in/) after login. Hospital and department availability could not be verified before mobile verification.
- For [AIIA Goa](https://aiiagoa.org/out-patient-department-opd-charges/), use the published counter and telephone details. No online booking route was verified.

## Privacy and confirmation

The tap or explicit voice instruction ends the call and opens a fixed HTTPS address in the same tab. The assistant sends no patient identifier, appointment, transcript or code in the link. Enter personal details and OTPs only with the official provider. The provider handles any payment, confirmation, rescheduling or cancellation. Medivo cannot read back its live inventory or confirmation. The practice calendar, reminders, swaps and pickup passes remain separate.

The server selects a route by facility ID from [the reviewed list](../../server/booking_portals.py). Refresh and replay do not trigger navigation. Recheck the public page and listing before changing any route. Refresh the OPD clips after editing the spoken guidance.

## Reproducible tests

Run with the project environment, a test portal URL and Google Chrome 135+ configured in CHROMIUM_PATH. The microphone test supplies synthetic speech through Chrome's microphone, runs real browser recognition and intercepts the outbound navigation before any hospital form is reached.

```sh
python -m deploy.portal.render_voices --opd
python -m pytest -q tests/test_booking_portals.py tests/test_hospitals.py tests/test_public_portal.py tests/test_narration.py
npm run build -- --mode portal
node tests/hospital-browser.mjs
TEST_PART=portal node tests/call-mic.mjs
```
