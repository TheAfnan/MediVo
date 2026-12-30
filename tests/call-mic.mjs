// End-to-end hands-free speech test. Synthetic WAVs replace only the input
// microphone. Chrome performs recognition. No recognition events are faked.
import { chromium } from "playwright";
import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
const base = process.env.PORTAL_URL,
  executablePath = process.env.CHROMIUM_PATH;
if (!base || !executablePath)
  throw Error("Set PORTAL_URL and CHROMIUM_PATH (Chrome 135+)");
const folder = fs.mkdtempSync(path.join(os.tmpdir(), "medivo-call-"));
const fixture = path.join(folder, "turn.wav");
const b = await chromium.launch({
  executablePath,
  args: [
    "--use-fake-device-for-media-stream",
    "--use-file-for-fake-audio-capture=" + fixture + "%noloop",
  ],
});
const nearby = process.env.TEST_PART === "nearby";
const care = process.env.TEST_PART === "care";
const lucknow = care || process.env.TEST_PART === "lucknow";
const branchBooking = process.env.TEST_PART === "branch-book";
const booking = branchBooking || process.env.TEST_PART === "portal";
const scenarios = branchBooking
  ? JSON.parse(
      fs.readFileSync(
        new URL("../server/regional_branches.json", import.meta.url),
        "utf8",
      ),
    )
  : [];
const cities = process.env.TEST_PART === "cities";
const regional = process.env.TEST_PART === "regional";
const opd = regional || cities || process.env.TEST_PART === "opd";
const matches = {
  en: [/GMCH Sector 32, Chandigarh/, /60 min before/],
  hi: [/AIIMS Rishikesh/, /90 min before/],
  mix: [/Institute of Ayurveda, Goa/, /150 min before/],
};
// Three different branches exercise spoken ranking, including an eye-care
// request with competing hospitals. The simulated caller is 165 m south.
const nearbyPins = nearby
  ? JSON.parse(
      fs.readFileSync(
        new URL("../src/hospitalPins.json", import.meta.url),
        "utf8",
      ),
    )
  : {};
const branches =
  process.env.REGIONAL === "1"
    ? { en: "bila-vyas", hi: "tez-dorika", mix: "mad-tpk" }
    : { en: "deoghar", hi: "tezpur", mix: "lko-netra-eye" };
let failures = 0;
for (const lang of ["en", "hi", "mix"]) {
  const branch = branches[lang];
  const provider = scenarios.find(
    (r) =>
      r.id === { en: "che-anna", hi: "tez-baptist", mix: "goa-redkar" }[lang],
  );
  const destination =
    provider?.url || "https://ors.gov.in/orsportal/selectAppointment";
  const [lat, lon] = nearbyPins[branch] ?? [];
  const from = lat - 0.00148;
  const p = await b.newPage({
    permissions: nearby ? ["microphone", "geolocation"] : ["microphone"],
    ...(nearby
      ? {
          geolocation: {
            latitude: from,
            longitude: lon,
            accuracy: 16,
          },
        }
      : {}),
    ignoreHTTPSErrors: new URL(base).hostname === "127.0.0.1",
    locale: "en-IN",
    viewport: { width: 390, height: 844 },
  });
  try {
    let clipsProvided = 0;
    const turns = [];
    const tools = [];
    const external = [];
    const ids = [];
    if (nearby) {
      await p.route("https://routing.openstreetmap.de/**", (r) => {
        external.push([
          turns.length,
          clipsProvided,
          new URL(r.request().url()).pathname.split("/").at(-1),
        ]);
        return r.fulfill({
          json: {
            code: "Ok",
            routes: [
              {
                duration: 130,
                distance: 498,
                geometry: {
                  coordinates: [
                    [lon, from],
                    [lon, lat],
                  ],
                },
              },
            ],
          },
        });
      });
      // Fix only the map provider responses. Chrome recognises the synthetic WAVs.
      await p.route("https://overpass-api.de/**", (r) =>
        r.fulfill({ json: { elements: [] } }),
      );
      await p.route("https://tile.openstreetmap.org/**", (r) => r.abort());
    }
    if (booking) {
      // Inspect the actual top-level navigation and stop before reaching the provider.
      await p.route(
        (url) =>
          url.protocol === "https:" && url.origin !== new URL(base).origin,
        async (route) => {
          const r = route.request();
          if (!r.isNavigationRequest()) return route.continue();
          external.push({
            url: r.url(),
            method: r.method(),
            navigation: r.isNavigationRequest(),
            referrer: (await r.allHeaders()).referer,
            body: r.postData(),
          });
          await route.fulfill({ status: 204 });
        },
      );
    }
    let visitDay;
    let uploads = 0;
    p.on("pageerror", (e) => {
      console.log(e.message);
      failures++;
    });
    p.on("request", (r) => {
      if (r.url().includes("/transcribe")) uploads++;
    });
    p.on("response", async (r) => {
      if (!r.url().endsWith("/voice/turn")) return;
      const body = await r.json();
      if (cities && body.answer?.date) visitDay = body.answer.date;
      if (booking || lucknow || opd) ids.push(body.answer?.ids);
      if (care) tools.push(body.answer?.tool);
      if (nearby) tools.push([body.answer?.pick, body.answer?.route]);
      turns.push([
        r.request().postDataJSON().text,
        opd
          ? (body.answer?.plan?.status ?? body.answer?.stage)
          : body.answer?.stage,
        body.lang,
      ]);
      console.log(lang, turns.at(-1));
      // Select the next synthetic utterance only after seeing the actual
      // question. With two visits, Medivo may need a spoken choice.
    });
    await p.goto(base, { timeout: 90000 });
    await p.locator(".voiceLaunch").click();
    await p.getByLabel("Speech language").selectOption(lang);
    await p.exposeFunction("provideClip", () => {
      const stage = turns.at(-1)?.[1];
      const clarify = care && tools.at(-1) === "save_check";
      // A recognizer can return “VS Hospital” for Vyas. Do not silently
      // infer a destination. Respond to Medivo’s spoken list as a patient would.
      const pickBranch =
        (opd || booking) && stage === "choose" && turns.length === 1;
      const extraTurn = turns[0]?.[1] === "choose" ? 1 : 0;
      const complete = nearby
        ? clipsProvided >= 3
        : clarify
          ? false
          : opd || booking || lucknow
            ? turns.length >= 2 + extraTurn
            : stage === "scheduled";
      const option = provider
        ? ids[0]?.indexOf(provider.id)
        : regional && lang === "en"
          ? 1
          : 0;
      const file = pickBranch
        ? "call-" +
          ["first", "second", "third"][option] +
          "-" +
          (lang === "en" ? "en" : "hi")
        : branchBooking && !turns.length
          ? "branch-book-" + lang
          : nearby
            ? "near-" + lang + Math.min(2, clipsProvided++)
            : clarify
              ? "follow-" + lang + "-yes"
              : lucknow
                ? "lucknow-" +
                  lang +
                  (turns.length ? (care ? "-save" : "-pick") : "-exam")
                : booking
                  ? "portal-" + lang + (turns.length ? "-open" : "-book")
                  : regional && !turns.length
                    ? "regional-" + lang
                    : cities && !turns.length
                      ? "city-" + lang
                      : opd
                        ? "opd-" + lang + (turns.length ? "-arrive" : "-find")
                        : !turns.length
                          ? "follow-" + lang + "-reminder"
                          : stage === "pick"
                            ? "call-second-" + (lang === "en" ? "en" : "hi")
                            : "follow-" + lang + "-yes";
      const clip = fs.readFileSync("tests/fixtures/" + file + ".wav");
      const data = Buffer.concat([
        clip.subarray(0, 44),
        Buffer.alloc(22400),
        complete ? Buffer.alloc(0) : clip.subarray(44),
        Buffer.alloc(128000),
      ]);
      data.writeUInt32LE(data.length - 8, 4);
      data.writeUInt32LE(data.length - 44, 40);
      fs.writeFileSync(fixture, data);
      return complete;
    });
    await p.evaluate(() => {
      const play = AudioBufferSourceNode.prototype.start;
      AudioBufferSourceNode.prototype.start = function (...args) {
        this.playbackRate.value = 4;
        return play.apply(this, args);
      };
      window.inputs = [];
      const get = navigator.mediaDevices.getUserMedia.bind(
        navigator.mediaDevices,
      );
      navigator.mediaDevices.getUserMedia = async (opts) => {
        const complete = await window.provideClip();
        const stream = await get(opts);
        window.inputs.push(stream.getAudioTracks()[0]);
        window.complete = complete;
        return stream;
      };
    });
    await p.locator(".record").click();
    if (booking) {
      const until = Date.now() + 80000;
      while (
        (!external.length || turns.length < 2) &&
        Date.now() < until &&
        !(await p.locator(".studio .error").count()) &&
        !(
          turns.length >= (turns[0]?.[1] === "choose" ? 3 : 2) &&
          turns.at(-1)[1] !== "handoff"
        )
      )
        await p.waitForTimeout(200);
      const key =
        provider?.id ||
        { en: "chandigarh", hi: "rishikesh", mix: "aiims" }[lang];
      if (turns[0]?.[1] === "choose") {
        assert.ok(ids.shift().slice(0, 3).includes(key));
        assert.equal(turns.shift()[2], lang);
      }
      assert.deepEqual(
        turns.map((t) => t.slice(1)),
        [
          ["portal", lang],
          ["handoff", lang],
        ],
      );
      assert.deepEqual(ids, [[key], [key]]);
      assert.equal(uploads, 0);
      // A paused cross-origin navigation blocks page.evaluate in Chrome.
      // A 204 leaves the original document alive so its tracks can be checked.
      assert.ok(
        await p.evaluate(
          () =>
            window.inputs.length >= 2 &&
            window.inputs.every((t) => t.readyState === "ended"),
        ),
      );
      assert.deepEqual(external, [
        {
          url: new URL(destination).href,
          method: "GET",
          navigation: true,
          referrer: undefined,
          body: null,
        },
      ]);
      console.log(
        "PASS",
        lang,
        "one tap, mic off before official portal, no referrer or data",
      );
      continue;
    }
    await p.waitForFunction(
      () =>
        (window.inputs.length >= 3 && window.complete) ||
        window.inputs.length >= 5 ||
        document.querySelector(".studio .error"),
      null,
      { timeout: nearby || opd || lucknow ? 110000 : 55000 },
    );
    assert.equal(await p.locator(".studio .error").count(), 0);
    if (nearby) {
      assert.deepEqual(
        turns.map((t) => t.slice(1)),
        [
          ["near_me", lang],
          ["near_me", lang],
        ],
      );
      const roadPoint = (y) => lon.toFixed(5) + "," + y.toFixed(5);
      assert.deepEqual(external, [
        [2, 3, roadPoint(from) + ";" + roadPoint(lat)],
      ]);
      assert.match(
        await p.locator(".geoVoice .geoMeasure strong").innerText(),
        /498 m/,
      );
      assert.deepEqual(tools, [
        [0, false],
        [0, true],
      ]);
      assert.equal(
        await p.locator(".geoVoice .geoRow").first().getAttribute("data-id"),
        branch,
      );
      assert.match(await p.locator(".voiceReply").innerText(), /16[0-9]/);
    } else if (lucknow) {
      assert.deepEqual(
        turns.map((x) => x.slice(1)),
        [
          ["localities", lang],
          ["detail", lang],
          ...(care && tools[1] === "save_check" ? [["detail", lang]] : []),
        ],
      );
      assert.equal(ids[0].length, 7);
      if (care) assert.equal(tools.at(-1), "save");
      if (care)
        assert.equal(
          await p.locator(".detailActions button[aria-pressed=true]").count(),
          1,
        );
      assert.deepEqual(ids[1], [
        care || lang === "mix" ? "lko-aliganj" : "lko-kgmu",
      ]);
      assert.match(
        await p.locator(".careSummary").innerText(),
        care || lang === "mix" ? /Basic eye exams/ : /Refraction/,
      );
    } else if (opd) {
      if (cities)
        assert.ok(visitDay && new Date(visitDay + "T00:00Z").getUTCDay() === 6);
      if (turns[0]?.[1] === "choose") {
        assert.equal(turns.shift()[2], lang);
        const options = ids.shift();
        if (regional && lang === "en")
          assert.deepEqual(options, ["bilaspur", "bila-vyas"]);
        else assert.equal(options[0], ids[0][0]);
      }
      const summer =
        cities &&
        lang === "en" &&
        visitDay.slice(5) >= "05-15" &&
        visitDay.slice(5) <= "07-14";
      assert.deepEqual(
        turns.map((x) => x.slice(1)),
        [
          ["weekly", lang],
          [summer ? "late" : "within", lang],
        ],
      );
      if (regional) {
        const expected = {
          en: "bila-vyas",
          hi: "tez-baptist",
          mix: "mang-partha",
        }[lang];
        assert.deepEqual(ids, [[expected], [expected]]);
        assert.match(
          await p.locator(".arrivalReport").innerText(),
          /min before/,
        );
      } else {
        assert.match(
          await p.locator(".hospitalPanel h3").innerText(),
          cities ? matches[lang][0] : /Guru Nanak/,
        );
        assert.match(
          await p.locator(".arrivalReport").innerText(),
          summer
            ? /At closing time/
            : cities
              ? matches[lang][1]
              : /60 min before/,
        );
      }
    } else
      assert.deepEqual(
        turns.map((x) => x.slice(1)),
        [
          ...(turns[0]?.[1] === "pick" ? [["pick", lang]] : []),
          ["offer", lang],
          ["scheduled", lang],
        ],
      );
    assert.equal(uploads, 0);
    await p.locator(".endCall").click();
    assert.ok(
      await p.evaluate(() =>
        window.inputs.every((t) => t.readyState === "ended"),
      ),
    );
    console.log(
      "PASS",
      lang,
      nearby
        ? branch + " one tap, nearby search, directions and mic released"
        : care
          ? "one tap, voice search, second hospital saved and mic released"
          : lucknow
            ? "one tap, real recognition, eye tests in Lucknow, spoken choice and mic released"
            : opd
              ? "One tap, real recognition, hospital found, arrival checked, tracks released"
              : "one tap, real recognition, spoken replies, reminder scheduled, tracks released",
    );
  } catch (e) {
    failures++;
    console.log(
      lang,
      e.message.slice(0, 300),
      (
        await p
          .locator(".studio")
          .innerText()
          .catch(() => "")
      ).slice(0, 330),
    );
  } finally {
    await p.close();
  }
}
await b.close();
fs.rmSync(folder, { recursive: true, force: true });
assert.equal(failures, 0);
