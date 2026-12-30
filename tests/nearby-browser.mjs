// Test the real patient portal and browser geolocation with synthetic GPS.
// Third-party requests are deterministic, and must omit precise GPS until routing.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { chromium } from "playwright";
const pins = JSON.parse(
  readFileSync(new URL("../src/hospitalPins.json", import.meta.url), "utf8"),
);
const url = process.env.PORTAL_URL;
const browser = await chromium.launch({
  executablePath: process.env.CHROMIUM_PATH,
});
const gps = { latitude: 26.86631, longitude: 80.91741, accuracy: 12 };
const point = (id, name, lat, lon) => ({
  id,
  type: "node",
  tags: { name, amenity: "hospital" },
  lat,
  lon,
});
const options = {
  ignoreHTTPSErrors: new URL(url).hostname === "127.0.0.1",
  viewport: { width: 1270, height: 840 },
};
const p = await browser.newPage({
  ...options,
  geolocation: gps,
  permissions: ["geolocation"],
});
const errors = [],
  lookups = [],
  routes = [];
p.on("pageerror", (e) => errors.push(e.message));
p.on("request", (r) => {
  if (
    r.url().includes("/api/") &&
    /26\.86631|80\.91741/.test(r.url() + (r.postData() || ""))
  )
    errors.push("GPS leak");
});
const coverage = async () => {
  for (const width of [320, 390, 670, 768, 1270]) {
    await p.setViewportSize({ width, height: 830 });
    assert.ok(
      await p.evaluate(
        () => document.documentElement.scrollWidth <= window.innerWidth + 1,
      ),
      String(width),
    );
  }
};
try {
  await p.route("https://tile.openstreetmap.org/**", (r) => r.abort());
  await p.route("https://overpass-api.de/**", async (r) => {
    const u = decodeURIComponent(r.request().url());
    lookups.push(u);
    if (lookups.length > 1) return r.abort();
    await r.fulfill({
      json: {
        elements: [
          point(1, "Example Hospital", 26.867, 80.9174),
          point(2, "Example Hospital", 26.867, 80.9174),
          point(3, "Far Hospital", 27.55, 80.94),
          point(4, "Invalid Hospital", 320, 802),
          {
            ...point(5, "Eye specialist hospital", 26.87, 80.919),
            type: "way",
            lat: undefined,
            lon: undefined,
            center: { lat: 26.87, lon: 80.919 },
          },
        ],
      },
    });
  });
  await p.route("https://routing.openstreetmap.de/**", async (r) => {
    routes.push(r.request().url());
    if (routes.length > 1) return r.abort();
    await r.fulfill({
      json: {
        code: "Ok",
        routes: [
          {
            duration: 121,
            distance: 570,
            geometry: {
              coordinates: [
                [80.91741, 26.86631],
                [80.9174, 26.867],
              ],
            },
          },
        ],
      },
    });
  });
  await p.goto(url, { timeout: 90000 });
  await p.locator(".careRow").first().waitFor();
  await coverage();
  assert.equal(lookups.length, 0);
  await p.locator(".careCity select").selectOption("");
  while (await p.locator(".careResults>.careGrid .loadCare").count())
    await p.locator(".careGrid .loadCare").click();
  assert.equal(await p.locator(".careRow").count(), 156);
  for (const sel of [".mapLaunch", ".directionLink"])
    assert.equal(await p.locator(".careRow " + sel).count(), 156);
  // A name-search fallback can look like a working map. Check the actual marker
  // and destination for every branch, before geolocation has been requested.
  const destinations = await p
    .locator(".careRow")
    .evaluateAll((rows) =>
      Object.fromEntries(
        rows.map((row) => [
          row.dataset.id,
          new URL(row.querySelector(".directionLink").href).searchParams.get(
            "destination",
          ),
        ]),
      ),
    );
  assert.deepEqual(Object.keys(destinations).sort(), Object.keys(pins).sort());
  for (const [id, [lat, lon, source]] of Object.entries(pins)) {
    assert.equal(destinations[id], [lat, lon].join(","), id);
    await p.locator(`[data-id="${id}"] .mapLaunch`).dispatchEvent("click");
    const dialog = p.locator(".geoDialog");
    await dialog.locator(".placeDot.focused").waitFor({ timeout: 5000 });
    const [map, provenance] = await dialog
      .locator(".geoSources a")
      .evaluateAll((as) => as.map((a) => a.getAttribute("href")));
    assert.equal(
      map,
      `https://www.openstreetmap.org/?mlat=${lat}&mlon=${lon}#map=17/${lat}/${lon}`,
      id,
    );
    assert.equal(provenance, source, id);
    assert.equal(
      await dialog.locator(".geoActions a").getAttribute("href"),
      "https://www.google.com/maps/dir/?api=1&destination=" +
        encodeURIComponent(destinations[id]),
      id,
    );
    await p.keyboard.press("Escape");
    await dialog.waitFor({ state: "detached" });
  }
  assert.equal(lookups.length, 0);
  console.log(
    "PASS 156 branch maps, markers, sources and coordinate destinations without GPS",
  );
  await p.locator(".nearLaunch").click();
  await p.locator(".geoRow").first().waitFor();
  assert.ok(
    lookups.length === 1 &&
      !/26\.86631|80\.91741|eye|token|Meera/i.test(lookups[0]),
  );
  assert.equal(
    await p.locator(".geoRow").first().getAttribute("data-id"),
    "osm-node1",
  );
  assert.equal(
    await p
      .locator(
        '.geoRow[data-id="osm-node2"],.geoRow[data-id="osm-node3"],.geoRow[data-id="osm-node4"]',
      )
      .count(),
    0,
  );
  assert.equal(routes.length, 0);
  assert.match(await p.locator(".geoMeasure").innerText(), /77 m/);
  await p.locator(".geoPrimary").click();
  await p.locator(".geoMeasure strong").waitFor();
  assert.match(routes[0], /80.91741,26.86631;80.91740,26.86700/);
  assert.match(
    await p.locator(".geoMeasure strong").innerText(),
    /570 m.*2 min/,
  );
  await p.locator(".geoFilters select").first().selectOption("Eye care");
  assert.equal(await p.locator(".geoMeasure strong").count(), 0);
  assert.equal(
    await p.locator(".geoRow").first().getAttribute("data-id"),
    "lko-kgmu",
  );
  await p.locator(".geoPick").nth(1).click();
  assert.equal(
    await p.locator(".geoName strong").innerText(),
    "Eye specialist hospital",
  );
  await p.locator(".geoFilters button").first().click();
  await coverage();
  await p.waitForTimeout(1150);
  await p.locator(".geoPrimary").click();
  await p.locator(".geoInfo [role=alert]").waitFor();
  assert.ok(await p.locator(".geoActions a").isVisible());
  await p.evaluate(() => localStorage.setItem("mv-language", "hi"));
  await p.reload();
  await p.locator(".careRow").first().waitFor();
  assert.equal(lookups.length, 1);
  await p.locator(".nearLaunch").click();
  await p.locator(".geoRow").first().waitFor();
  assert.match(await p.locator(".geoNote").innerText(), /लाइव खोज/);
  await coverage();
  await p
    .context()
    .setGeolocation({ latitude: 28.5688, longitude: 77.2136, accuracy: 9 });
  await p.locator(".geoToolbar button").first().click();
  await p.locator(".geoRow").first().waitFor();
  assert.equal(
    await p.locator(".geoRow").first().getAttribute("data-id"),
    "aiims",
  );
  assert.ok(
    !/26\.86631|80\.91741/.test(
      await p.evaluate(() => JSON.stringify([localStorage, sessionStorage])),
    ),
  );
  // Keep Overpass offline. A point 5 metres south of each branch should
  // select that branch from the directory, even after changing cities.
  for (const [id, [lat, lon]] of Object.entries(pins)) {
    await p.context().setGeolocation({
      latitude: lat - 0.000045,
      longitude: lon,
      accuracy: 3,
    });
    await p.locator(".geoToolbar button").first().dispatchEvent("click");
    const first = p.locator(".geoRow").first();
    await p.waitForFunction(
      (key) => {
        const row = document.querySelector(".geoRow");
        return (
          row?.dataset.id === key &&
          row.querySelector(".geoPick b")?.textContent === "5 मी"
        );
      },
      id,
      { timeout: 5000 },
    );
    assert.equal(
      await first.locator(".geoPick").getAttribute("aria-pressed"),
      "true",
      id,
    );
    assert.equal(
      new URL(
        await first.locator(".geoRowActions a").getAttribute("href"),
      ).searchParams.get("destination"),
      destinations[id],
      id,
    );
    assert.equal(
      await p.locator(".geoSources a").nth(1).getAttribute("href"),
      pins[id][2],
      id,
    );
  }
  assert.equal(routes.length, 2);
  console.log(
    "PASS 156 nearest results at 5 m, Hindi distances and directions with Overpass unavailable",
  );
  const denied = await browser.newPage({ ...options, permissions: [] });
  await denied.goto(url);
  await denied.locator(".nearLaunch").click();
  await denied
    .getByText(/Location permission is off/)
    .waitFor({ timeout: 5000 });
  await denied.locator(".nearLaunch").click();
  await denied.locator(".careSearch input").fill("eye test");
  await denied.waitForFunction(
    () => document.querySelectorAll(".careRow").length === 7,
  );
  assert.deepEqual(errors, []);
  console.log(
    "PASS all 156 links, OSM map, 2 cities, distances, routes, precision/privacy, filters, duplicates, denial, network fallback, mobile and desktop",
  );
} finally {
  await browser.close();
}
