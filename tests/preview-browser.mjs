// Intercept every route. Both HTTPS origins are fixtures and all requests
// to the app are sent only to the isolated test database via port 3101.
import { chromium, request } from "playwright";
import fs from "node:fs";
import assert from "node:assert/strict";
const app = "https://demo--3101--preview.chatgpt.site";
const viewer = "https://chatgpt.com";
const automatic = fs.existsSync(".test-browser/private-meera-demo");
const b = await chromium.launch({
  executablePath: process.env.CHROMIUM_PATH || "/usr/bin/chromium",
});
const ctx = await b.newContext({
  viewport: { width: 1230, height: 860 },
  reducedMotion: "reduce",
});
const errors = [];
ctx.on("weberror", (e) => errors.push(e.error().message));
let partitioned = false;
let codeRequests = 0;
let blockAppCookies = false;
await ctx.route("**/*", async (route) => {
  const req = route.request(),
    url = new URL(req.url());
  if ([viewer, "https://untrusted.invalid"].includes(url.origin))
    return route.fulfill({
      contentType: "text/html",
      body:
        '<!DOCTYPE html><style>*{margin:0;border:0}iframe{width:100vw;height:100vh}</style><iframe title="Medivo" src="' +
        app +
        "/" +
        url.search +
        '"></iframe>',
    });
  if (url.origin !== app) return route.abort();
  if (["/api/code", "/api/code/inline", "/api/verify"].includes(url.pathname))
    codeRequests++;
  const h = await req.allHeaders();
  if (blockAppCookies) delete h.cookie;
  delete h["accept-encoding"];
  const proxy = await request.newContext({ baseURL: "http://127.0.0.1:3101" });
  try {
    const res = await proxy.fetch(url.pathname + url.search, {
      method: req.method(),
      headers: h,
      data: req.postDataBuffer() ?? undefined,
      timeout: 60000,
    });
    if (url.pathname === "/api/demo/start" && h["x-medivo-panel"] === "1") {
      const set =
        res
          .headersArray()
          .find(
            (v) =>
              v.name.toLowerCase() === "set-cookie" &&
              v.value.startsWith("mv_panel_patient="),
          )?.value || "";
      partitioned = [
        "HttpOnly",
        "Secure",
        "Partitioned",
        "SameSite=none",
      ].every((token) => set.includes(token));
    }
    if (url.pathname.startsWith("/api/"))
      console.log(req.method(), url.pathname, res.status());
    if (blockAppCookies) {
      const headers = res.headers();
      delete headers["set-cookie"];
      await route.fulfill({ response: res, headers });
    } else await route.fulfill({ response: res });
  } finally {
    await proxy.dispose();
  }
});
async function checkAutoEntry(page, view) {
  const before = codeRequests;
  for (let i = 0; i < 2; i++) {
    if (i) await page.reload();
    await view.locator(".voiceLaunch").waitFor();
    assert.match(await view.locator("body").innerText(), /Meera/);
    assert.equal(await view.locator(".signin").count(), 0);
    await view.locator(".userToggle").click();
    await view.locator(".menu button").click();
    await view.locator(".directProfile").first().waitFor();
  }
  assert.equal(codeRequests, before);
  console.log("PASS Open, sign out and reopen as Meera without a code");
}
async function checkManualMeera(view) {
  const before = codeRequests;
  await view.locator(".useId").click();
  await view.locator("#patient").fill("mv1042");
  await view.getByRole("button", { name: /Open Meera/ }).click();
  await view.locator(".voiceLaunch").waitFor();
  assert.match(await view.locator("body").innerText(), /Meera/);
  assert.equal(codeRequests, before);
  await view.locator(".userToggle").click();
  await view.locator(".menu button").click();
  await view.locator(".directProfile").first().waitFor();
  console.log(
    "PASS Entering MV-1042 manually opens the dashboard without a code",
  );
}
try {
  const page = await ctx.newPage();
  page.setDefaultTimeout(70000);
  const f = page.frameLocator("iframe");
  await page.goto(viewer + "/");
  if (automatic) await checkAutoEntry(page, f);
  await f.locator(".directProfile").first().waitFor();
  assert.equal(await f.locator(".directProfile").count(), 2);
  if (automatic) await checkManualMeera(f);
  await page.screenshot({ path: "evidence/preview-picker.png" });
  for (const width of [360, 768, 1230]) {
    await page.setViewportSize({ width, height: 860 });
    assert(
      await f
        .locator("html")
        .evaluate((e) => e.scrollWidth <= window.innerWidth),
    );
  }
  await f.locator(".useId").click();
  await f.locator("#patient").fill("MV-3010");
  await f.locator(".primary").click();
  await f.locator(".inboxCallout button").click();
  await f
    .locator("#inlinePin")
    .fill(fs.readFileSync(".test-browser/inbox-pin.txt", "utf8").trim());
  await f.locator("dialog .primary").click();
  await f.locator("dialog").waitFor({ state: "detached" });
  assert.equal((await f.locator("#code").inputValue()).length, 6);
  assert.equal(ctx.pages().length, 1);
  await f.locator(".primary").click();
  await f.locator(".voiceLaunch").waitFor();
  assert.match(await f.locator("body").innerText(), /Riya/);
  console.log(
    "PASS Same-panel PIN-protected code and patient verification without an extra tab",
  );
  await f.locator(".userToggle").click();
  await f.locator(".menu button").click();
  await f.locator(".directProfile").filter({ hasText: "Meera" }).click();
  await f.locator(".voiceLaunch").waitFor();
  assert.match(await f.locator("body").innerText(), /Meera/);
  assert.equal(ctx.pages().length, 1);
  console.log("PASS Meera profile button, no code, no new tab");
  await f.locator(".userToggle").click();
  await f.locator(".menu button").click();
  await f.locator(".directProfile").first().waitFor();
  await page.goto(viewer + "/?demo=meera");
  await f.locator(".voiceLaunch").waitFor();
  assert.match(await f.locator("body").innerText(), /Meera/);
  assert(partitioned);
  console.log(
    "PASS Direct Meera demo in a simulated ChatGPT frame with secure, partitioned cookie",
  );
  await page.reload();
  await f.locator(".voiceLaunch").waitFor();
  await f.locator(".visit").first().waitFor();
  await page.evaluate(() => document.fonts.ready);
  await page.screenshot({ path: "evidence/preview-direct.png" });
  console.log("PASS Session retained after refresh");
  const tab = await ctx.newPage();
  tab.setDefaultTimeout(75000);
  await tab.goto(app + "/");
  if (automatic) await checkAutoEntry(tab, tab);
  await tab.locator(".directProfile").first().waitFor();
  console.log("PASS Standalone sign-in is separate");
  await tab.goto(app + "/?demo=arjun");
  await tab.locator(".voiceLaunch").waitFor();
  assert.match(await tab.locator("body").innerText(), /Arjun/);
  assert.match(await f.locator("body").innerText(), /Meera/);
  assert.equal(tab.url(), app + "/");
  console.log(
    "PASS Direct Arjun sign-in in a standalone tab and automatic removal of the demo query",
  );
  await tab.goto("https://untrusted.invalid/");
  assert(!tab.frames().some((frame) => frame.url() === app + "/"));
  console.log("PASS Another site cannot embed the patient dashboard");
  if (automatic) {
    const before = codeRequests;
    blockAppCookies = true;
    await page.goto(viewer + "/");
    await f.locator(".voiceLaunch").waitFor();
    assert.match(await f.locator("body").innerText(), /Meera/);
    await tab.goto(app + "/meera");
    await tab.locator(".voiceLaunch").waitFor();
    assert.match(await tab.locator("body").innerText(), /Meera/);
    assert.equal(codeRequests, before);
    assert.equal(await tab.locator("#code").count(), 0);
    console.log(
      "PASS Embedded and direct /meera entry with all app cookies blocked",
    );
  }
  assert.deepEqual(errors, []);
} finally {
  await b.close();
}
