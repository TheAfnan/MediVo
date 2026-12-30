# Nearby hospitals, maps and routes

Select **Near me** on Find care or ask the web assistant. Allow location in the browser. A phone with precise location usually gives a better result than a laptop using Wi-Fi. Use **Refresh** after moving. Return to city search to clear the location. The browser permission can also be revoked in site settings.

| English | हिन्दी | Hinglish |
|---|---|---|
| Show hospitals near me | मेरे आस-पास अस्पताल दिखाओ | Mere aas paas eye hospital dikhao |
| Directions to the second hospital | दूसरे अस्पताल का रास्ता दिखाओ | Doosre hospital ka rasta dikhao |
| Share my location for directions | लोकेशन शेयर करके रास्ता दिखाओ | Location share karke route dikhao |

The first three results support voice selection. Confirm the selected branch. On the nearby results screen, the last voice command or **Show driving route** sends the start and destination to the routing service. An ordinary request for directions selects the hospital and shows its location. **Directions** opens the destination in Google Maps for navigation. Your maps app may ask for its own permission.

## Data and limitations

- Results combine mapped directory branches with nearby, named OpenStreetMap hospitals. The ordinary directory, booking links and appointment records stay separate. New community results have an OSM source link and no implied medical verification. A pin may represent a building or campus. Confirm the entrance, services and opening hours before leaving.
- Straight-line distance uses the Haversine formula. The default radius is 10 km, with 2 and 5 km filters. The blue marker is your position. Numbered pins correspond to the visible list. Select **Show more** for more pins. Road distance and driving time use OSRM without traffic. If the route fails, the address and navigation link remain available.
- All **156 directory branches in 15 cities** have a sourced destination for Near me, map view, and directions. There are 102 in Lucknow and 54 across the other 14 cities. [Review the 36 regional additions, hours and appointment channels](regional-hospitals.md). [Review the 59 additions and branch matches](hospital-pin-review.md). The 10 km radius still applies. When a future entry lacks a confirmed pin, address search remains available and the branch is excluded from distance ranking. Public and private filters rely on declared ownership in the directory. The eye test filter requires a published test listing.
- [Hospital pin data](../../src/hospitalPins.json) records latitude, longitude and source. OpenStreetMap data © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), licensed under the [Open Database License](https://opendatacommons.org/licenses/odbl/1-0/). Other sources include provider websites, named public listings and campus records. Use **Pin source** on the map to check the individual record. [Leaflet license](../../licenses/leaflet.txt).
- A browser keeps the nearby fix in memory for up to five minutes. The map service sees your IP and the viewed tiles. A coarse regional query goes directly to Overpass without search words, profile or exact GPS coordinates. With an unavailable Overpass service only sourced directory pins are ranked. Map traffic uses the site origin as referrer. No GPS fields are sent to Medivo, the voice service, calendar or browser storage.
- Public [tiles](https://operations.osmfoundation.org/policies/tiles/), [Overpass](https://dev.overpass-api.de/overpass-doc/en/preface/commons.html) and [FOSSGIS routing](https://routing.openstreetmap.de/about.html) are shared, best-effort services for this prototype. Use a dedicated provider or self-host before high-volume use. There is no background tracking or automatic route polling.

## Verification

Run against the HTTPS patient portal with PORTAL_URL and CHROMIUM_PATH set. The browser suite verifies each branch’s marker, pin source and coordinate-based directions without GPS. It then tests from 5 m south of each destination with simulated GPS and Overpass offline. It intercepts external map and routing requests. The microphone test uses Chrome speech recognition with synthetic audio and simulated locations near AIIMS Deoghar (English), LGBRIMH Tezpur (Hindi) and Netra Eye Care in Khargapur (Hinglish). It checks the coordinates sent to the intercepted routing service after spoken consent. It needs a compatible Chrome installation and network. Check actual tiles, routing and phone GPS separately.

~~~sh
.venv/bin/python -m pytest -q tests/test_near_me.py tests/test_care.py tests/test_lucknow.py tests/test_hospitals.py tests/test_booking_portals.py tests/test_public_portal.py tests/test_narration.py
node tests/nearby-browser.mjs
TEST_PART=nearby node tests/call-mic.mjs
~~~

If a local voice is unavailable, one public language pack is fetched for nearby speech. This keeps exact distances and OSM names off the speech server. Packs contain mapped directory names and rounded distance prompts. For community-only entries without a local voice, the name appears on screen and the distance is spoken. Rebuild with the existing Piper models via `.venv/bin/python -m deploy.portal.render_nearby` after changing the pin list. Rebuild fixed OPD prompts via `.venv/bin/python -m deploy.portal.render_voices --opd`.
