# Call Medivo from an Indian keypad phone

Use an **Exotel trial ExoPhone** for the number and a **Render Free** web service for Medivo. A computer is useful for the initial setup. The person calling needs only an ordinary phone with keypad tones.

**Before you spend anything** · Exotel [describes a seven-day trial](https://developer.exotel.com/docs/getting-started/trial-account) with one virtual number, limited inbound calls and credits. Availability and the actual trial end date come from your dashboard. A trial can expire or run out of credit. Your SIM's normal call tariff applies. Skip any paid upgrade, card request or deposit if you want a zero-spend test.

## 1. Check that you can receive calls

[Start an Exotel trial](https://my.exotel.com/auth/register). Choose **India** and **Voice**, enter accurate details, and complete the phone verification yourself. Use only a team or institution you can represent. Exotel says KYC is required for production. Check any extra account requirements with Exotel before sharing documents.

1. Under **ExoPhones**, find your assigned number. If possible, use a different phone for the account and the test caller. Verify the test number under **Settings → Whitelist Numbers** if required.
2. Check **Incoming → App URL** for **POST**. Medivo uses [Exotel’s synchronous Programmable Voice instructions](https://developer.exotel.com/docs/exoml/programmable-voice). A status callback, a Passthru applet or the asynchronous Legs event endpoint has a different purpose.
3. If you see only a flow builder, ask Exotel support the following before continuing.

> Can you enable an incoming HTTP POST App URL on my Indian trial ExoPhone at no cost? I need synchronous ExoML responses with Play for HTTPS WAV files, Play nested in Gather for keypad input including # and *, and Say for fallback speech in Hindi and English. This is an inbound student prototype with fictional patients. Can my test phone call it during the trial?

If unavailable, you can test that the number rings with Exotel’s built-in Greeting applet. That only checks the number. The Medivo menu needs the App URL feature.

## 2. Put the demo online

[Deploy the Medivo phone service to Render](https://render.com/deploy?repo=https://github.com/TheAfnan/MediVo)

1. Sign in to Render. Review **one Free web service** in Singapore and **no paid resources**. Select **Apply** or **Deploy** only if the estimate is zero. Keep the service within the [free allowances](https://render.com/docs/free). Avoid a payment method or set a zero spending limit where available.
2. Wait until the service is **Live**. Open its assigned HTTPS address ending in `.onrender.com`. The page should say **Connect your first call**. If it is still waking up, reload once the service is live.
3. In **Render → your service → Environment**, reveal and copy the auto-generated `MEDIVO_SETUP_KEY`. Use this only on your own service's original Render URL. It is separate from your Render password and Exotel credentials.

If the deploy link is unavailable, create a **New Blueprint** in Render from `https://github.com/TheAfnan/MediVo`, branch `main`, file `render.yaml`. This service is for the phone trial only. The patient portal, test inbox and staff console stay separate.

![Medivo phone setup page with empty fields](https://raw.githubusercontent.com/TheAfnan/MediVo/main/evidence/india-setup.png)

## 3. Connect the number

1. On your own setup page, fill in the **Exotel account SID** from Exotel API settings, your **trial ExoPhone**, the **keypad phone you will call from**, and the Render setup key. For a landline, include the area code. Use the ten-digit national number or its +91 version.
2. Select **Create App URL**. Copy the private URL into **Exotel → ExoPhones → your number → Incoming → App URL**, choose **POST** and save. Keep call recording off. Select **Show demo PIN** if you plan to test appointments.
3. Refresh the Render page before dialling if it has been idle for 15 minutes. After sleep, a restart can take about a minute. The same setup details regenerate the same link and PIN. The page clears its fields after five minutes.

**Keep the generated URL, key and PIN private.** The setup page calculates the URL locally in your browser. No Exotel API token, password, OTP or identity document belongs in this page, GitHub or chat.

## 4. Make a real call

Dial the trial ExoPhone from the phone entered above. Wait for each prompt.

| What to try | Keys |
|---|---|
| Hindi directions | **1 → 5 → 1** |
| English directions | **2 → 5 → 1** |
| Hinglish directions | **3 → 5 → 1** |
| Meera's appointments | Choose a language, then **1 → 1042 → demo PIN → 2** |
| Make a change | In Meera’s menu use **1** to book, **3** to move or **4** to cancel. Listen to the readback. Press **#** to approve. |
| Navigation | **9** repeats a menu. **\*** goes back. **8** switches language in the private menu. |

For the first three tests, expect to hear the Malviya Nagar clinic. Hang up and call again to test the next language. The caller listens and uses keys. Pronunciation, local call routing and key recognition still need to be checked on the Indian phone network.

If a call ends immediately, verify the service is awake, check the trial balance and make sure the incoming route is set to POST. For a 403 error, check your SID, caller ID and destination, then generate the URL again. The caller must send a visible number. Avoid sharing full webhook logs or screenshots with private fields.

## Medivo voices on the phone

The same Piper voices used by the patient portal speak the call prompts. Priyamvada reads Hindi and Hinglish. Lessac reads English. Exotel downloads [Play](https://developer.exotel.com/docs/exoml/verbs/play) audio over HTTPS as 8 kHz, mono, signed 16-bit PCM WAV. The welcome message and menus play inside Gather. Appointment details play before Gather so that a key cannot skip the confirmation read-back. If the server cannot assemble an exact prompt, it sends the whole original message using carrier Say.

After updating an existing service, keep its private App URL and setup key unchanged. Check the public greeting at `/samples/welcome.wav` and the three welcome menus at `/samples/hi.wav`, `/samples/en.wav` and `/samples/mix.wav`. Those public samples contain no appointment details. Use the private App URL for Exotel. The actual audio URLs are random, stop working on the next step and expire after at most two minutes. Never publish those URLs. Receiving the samples only verifies the server. Call from the configured phone to verify carrier routing and DTMF.

To regenerate the phone clips after a script change, run these commands from the repository root with the pinned dependencies installed.

```sh
python -m server.download_models --prompts-only
OPENBLAS_NUM_THREADS=1 python -m deploy.voice.render_calls
MEDIVO_COLD=1 python -m pytest -q tests/test_india.py tests/test_gateway.py tests/test_phone.py
```

The offline builder takes the portal calendar and clock recordings and synthesizes new scripts with the same models. It uses a low-pass resampler and leaves headroom for telephone codecs. Add `--rebuild` after updating the speech models or audio processing. The phone server uses the compressed PCM libraries without running model inference. See [third-party voice credits](../../licenses/README.md).

## Limits and cleanup

This demo runs a separate, temporary copy of the Medivo scheduling engine. Only fictional data belongs here. Its visits can reset when Render sleeps or redeploys. Exotel and hosting providers may process caller information, request paths, call metadata and key presses.

The incoming URL is a private access link bound to the account and the two numbers. It does not authenticate the carrier independently. Further steps use per-call tokens. For a real clinic, require verified carrier requests, appropriate data hosting, persistent storage and a privacy review. Rotate the setup key and redeploy if the URL leaks. Remove the Exotel route and delete the trial Render service after testing.

**Test evidence** · The automated suite exercises form POSTs and [ExoML Gather](https://developer.exotel.com/docs/exoml/verbs/gather), all three languages, directions, private access, booking, rescheduling, cancellation and duplicate confirmation. Browser checks verify that the setup key stays local and the generated link and PIN match the server. A physical carrier call still needs an activated line.
