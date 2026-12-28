# Phase 9B · Call Medivo from a keypad phone

**Activation pending.** The incoming call service needs a voice number and a public HTTPS host. The web preview rehearses the patient journey. It does not assign a number, make a paid call or verify a mobile carrier.

For a temporary Indian number, see the [Exotel and Render trial guide](09b-india.md). The dedicated Twilio setup below is a separate option.

![Medivo incoming call screen](../../evidence/phase9b-line.png)

## What a caller does

| Press | What happens |
|---|---|
| 1 / 2 / 3 at the greeting | Hear Hindi, English or Hinglish |
| 5 after choosing the language | Hear clinic directions and what to bring, without identifying yourself |
| 1 after choosing the language | Enter the four digits printed after MV on your card, then your six-digit clinic phone PIN |
| 1 / 2 / 3 / 4 in the private menu | Book, check, move or cancel a visit |
| 5 / 0 in the private menu | Hear the clinic guide or request help from the demo desk |
| 6 / 7 when offered | Previous or next five choices |
| 8 in the private menu | Switch language |
| 9 / * in menus | Repeat or go back |
| # after the readback | Approve the specific change or submit the staff request |

On a connected line a caller needs ordinary voice service and a tone-dialling keypad. No smartphone, data plan, browser, speech input or SMS is required. The caller hears prompts and responds with keys. The staff option creates a review request. It does not transfer a call to a live operator.

If the call drops after confirmation, dial again and check upcoming visits before retrying. If a slot disappears, review a fresh choice before confirming again. If a shared phone is being used, enter the PIN privately and hang up when done.

## Rehearse in the browser

Open **Try an incoming call** from the dashboard or open `/line`. On a local [rehearsal installation](../../README.md), use [Meera’s line](http://127.0.0.1:3118/line?demo=meera). Press the green key or select a language. For private services, use the ID and practice PIN shown on the practice card. The browser can only rehearse its signed-in patient. Practice PINs are temporary and separate from clinic-issued PINs. Calendar changes affect that installation’s demo records.

## Activate a dedicated demo line

1. Pick a provider number with inbound **Twilio Programmable Voice**, DTMF and HTTPS callback support. For India, review [Twilio’s current country guidelines](https://www.twilio.com/en-us/guidelines/in/voice) and ask about an India-reachable toll-free line, local documentation, eligibility, cross-network reachability and charges. Check actual dialling from the networks your audience uses before advertising a number. A trial account may have calling restrictions. No number or paid service is included.
2. Use a Linux x86-64 server with Docker Engine and Compose v2. Point a DNS hostname at the server, allow inbound TCP 80 and 443, and let Caddy obtain a TLS certificate. A private preview login prevents carrier access. Use a dedicated public hostname for the gateway.
3. From the project root, prepare the private configuration. Keep the values on the server, outside chat, commits and shared screenshots.

~~~sh
cd deploy/voice
umask 077
cp -n .env.example .env
chmod 600 .env
~~~

| Variable | Set this on the server |
|---|---|
| MEDIVO_VOICE_DOMAIN | Public hostname such as line.example.org, without protocol or path |
| TWILIO_ACCOUNT_SID | SID of the account that owns the number |
| TWILIO_AUTH_TOKEN | That account’s active Auth Token for webhook validation |
| MEDIVO_VOICE_NUMBER | The exact inbound number in E.164 format, including + and country code |

4. Fill in `.env` using a private editor. Start the gateway from `deploy/voice` and check its public endpoint. Replace the example host.

~~~sh
docker compose config -q
docker compose up -d --build
docker compose ps
curl -fsS https://line.example.org/healthz
curl -sS -o /dev/null -w '%{http_code}\n' -X POST https://line.example.org/voice/incoming
~~~

The health check should return an OK result. The unsigned POST should return 403. Never expose the database, operator screens or a demo sign-in through this hostname.

5. In Twilio Console, open the number’s Voice configuration. Under **A call comes in**, select **Webhook** using **HTTP POST**. Use the same HTTPS hostname configured above. Save the settings.

| Event | Endpoint |
|---|---|
| Incoming call | `https://line.example.org/voice/incoming` |
| Call status changes, POST | `https://line.example.org/voice/status` |
| Per-key actions | Generated automatically under `/voice/step/` |

Leave query strings and trailing slashes off these URLs. The exact URL is part of the [signature check](https://www.twilio.com/docs/usage/security#validating-requests). Medivo uses [DTMF Gather](https://www.twilio.com/docs/voice/twiml/gather) with the terminating key disabled so that # can confirm a proposal. The carrier renders [English and Hindi speech](https://www.twilio.com/docs/voice/twiml/say/text-speech). Hinglish uses mixed-language text with the Hindi voice.

6. On the clinic computer, confirm the intended **fictional** patient and issue a PIN. Hand it to the caller privately, for example on a paper card. The patient only needs the four ID digits and PIN.

~~~sh
docker compose exec gateway python -m server.line issue MV-1042
~~~

Issuing a replacement invalidates the older credential. To remove access, run `docker compose exec gateway python -m server.line revoke MV-1042`. Never put a PIN in a URL or the environment file.

## Before a live demonstration

- Call the assigned number from a physical keypad phone, start with Hindi, English and Hinglish on separate calls, and listen for intelligible dates, times and names. Check 5 for public directions.
- Sign in with the clinic card. Check Meera’s visits with 2. On an isolated calendar, book a dental visit, confirm with #, hang up and dial again. Check the new visit, move it, check again and cancel only the new test visit.
- Hang up during an unconfirmed offer. Check that the calendar is unchanged. Try a wrong PIN and check that no appointment is spoken. Check a second mobile network and confirm the number’s fees before sharing it.
- If a signed request fails, check the exact public hostname, E.164 destination, owning account and active token. The phone line accepts inbound calls only. Keep recording disabled and limit access to provider logs, which can include digits, phone numbers and prompt text.

## Data and operation

The Docker deployment uses the existing Medivo scheduling engine and an isolated PostgreSQL calendar in the persistent `calendar` volume. The personal Cloud preview and a new deployment have separate data. Preserve the volume and its keys together. Avoid deleting volumes during upgrades. A single worker keeps calls in memory for up to ten minutes. Restarting it ends current calls. Three failed sign-ins or three consecutive invalid or silent responses end a call. Database limits also apply across calls.

To use an existing private Linux installation’s **synthetic** calendar, run `.venv/bin/python -m server.gateway` in its project root under the same OS account as the portal. Supply `MEDIVO_VOICE_ORIGIN` as the exact HTTPS origin, plus the SID, token and number above. Proxy the dedicated public hostname only to loopback port 3109. Use `.venv/bin/python -m server.line issue MV-1042` there. Keep the patient portal on its own private port. This path shares the installation’s `.runtime` folder.

Use fictional records only. A provider processes caller metadata, keypad input and speech text. Review provider retention, consent, security and applicable healthcare requirements before considering real patient data.

## Verification

[GitHub run for the Phase 9B application commit](https://github.com/TheAfnan/MediVo/actions/runs/52321494319) passed 351 backend tests, including 11 incoming-call tests. Chromium exercised the simulator, practice entry, guest directions, private visits, audio and language changes. Signed requests used generated test credentials. The Docker image was also started in an isolated network. Signed HTTP requests exercised all three languages, clinic PIN issuance and revocation, appointment lookup and directions over loopback. The carrier, public DNS and TLS were outside this test. These checks cannot establish carrier reachability, billing or handset audio quality.

~~~sh
npm ci
npm run build
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m pytest -q tests
.venv/bin/python -m server.download_models --prompts-only
PHONE_AUDIO=1 bash tests/release_browser.sh line-browser phone-browser
~~~

Use the [project setup](../../README.md) for Python, Node and Chromium. Run one backend suite at a time because the fixtures reseed a shared disposable database.
