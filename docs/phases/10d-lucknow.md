# Phase 10D · Lucknow hospitals and eye tests

Choose **Talk to Medivo** or **Find a hospital → Lucknow**. To see the entire local directory, say “Lucknow ke saare hospitals dikhao”.

## Try a voice search

- “मुझे लखनऊ में आँखों की जाँच करवानी है। कौन सा अस्पताल अच्छा है?”
- “Where can I check my eyesight in Lucknow?”
- “Mujhe Lucknow mein eye test karwana hai, kaunsa hospital best hai?”

Medivo reads three options at a time. Ask for “aur options”, “सरकारी”, “Gomti Nagar” or “second option ka number”. The first three matches on screen follow the spoken order. [Near me](near-me.md) now uses the browser location with permission. Search an area manually if permission is off. Medivo has no comparative outcome data. Check an uploaded voice note's transcript before sending it.

## What the listings cover

The 29 December 2026 review covers **102 hospitals, branches and clinics**, with 47 named localities. Public sources do not establish full district coverage.

- **22** entries draw on hospital websites, the [Lucknow district directory](https://lucknow.nic.in/public-utility-category/hospitals/) or the [government ORS selector](https://ors.gov.in/orsportal/selectAppointment). Each detail page links to its sources.
- **80** additional entries come from the [IFFCO Tokio city directory](https://www.iffcotokio.co.in/health-insurance/city/lucknow). The import excludes overlaps and ambiguous or out-of-city addresses. Confirm current services, opening times and coverage with the provider. These entries do not qualify for the confirmed eye-test filter.
- **Seven** providers specifically describe eye exams or refraction. These include [KGMU](https://www.kgmu.org/department_details.php?dept_type=2&dept_id=21&page_type=about_us), [Eye-Q Aliganj](https://www.eyeqindia.com/hospital/eye-hospitals-lucknow-aliganj/), [SAM Eye Hospital](https://www.centreforsight.net/eye-hospitals-in-india/lucknow/sam-eye-hospital-lucknow), [Dr Agarwals](https://www.dragarwal.com/eye-hospitals/lucknow/), [ASG Nirala Nagar](https://www.asgeyehospital.com/hospital/nirala-nagar-lucknow/), [ASG Gomti Nagar](https://www.asgeyehospital.com/hospital/gomtinagar-lucknow/) and [Lucknow Eye Centre](https://lucknoweyecentre.com/). The listing cannot guarantee an available slot or a specific test on a given day.

Where a local eye centre lacks published evidence of the requested test, Medivo asks the patient to confirm before travelling. The [KGMU eye OPD](https://www.kgmu.org/department_details.php?dept_type=2&dept_id=21&page_type=out_patient_services) and [RML roster](https://www.drrmlims.ac.in/Assets/pages/common/Opd_Schedule.pdf) indicate clinic days. Counter hours are shown only with separate evidence. Patients complete real booking actions directly with the provider.

## Regression checks

Set PORTAL_URL to the HTTPS demo and CHROMIUM_PATH to Chrome 135 or later. Use synthetic clips only. The upload test declines the booking prompt and checks that demo visits stay unchanged.

~~~sh
.venv/bin/python -m pytest -q tests/test_lucknow.py tests/test_hospitals.py tests/test_booking_portals.py tests/test_narration.py tests/test_public_portal.py
.venv/bin/python tests/lucknow_portal.py
TEST_PART=lucknow node tests/call-mic.mjs
~~~
