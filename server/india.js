// Derive the private Exotel URL locally. No form submission, storage or analytics.
const get = (id) => document.getElementById(id);
const bytes = (s) => new TextEncoder().encode(s);
const national = (s) =>
  s.replace(/[- ()]/g, "").match(/^(?:\+?91|0)?([1-9][0-9]{9})$/)?.[1];
const form = get("setup");
let timer;
function clearDetails() {
  clearTimeout(timer);
  form.reset();
  get("url").value = "";
  get("pin").textContent = "";
  get("result").hidden = true;
  get("error").textContent = "";
  get("copy").textContent = "Copy App URL";
  get("show").hidden = false;
  form.hidden = false;
}
window.addEventListener("pagehide", clearDetails);
get("clear").onclick = () => {
  clearDetails();
  get("sid").focus();
};
get("copy").onclick = async () => {
  try {
    await navigator.clipboard.writeText(get("url").value);
    get("copy").textContent = "Copied";
  } catch {
    get("url").select();
    get("copy").textContent = "Select Copy on your device";
  }
};
get("show").onclick = () => {
  get("pin").hidden = false;
  get("show").hidden = true;
};
form.onsubmit = async (event) => {
  event.preventDefault();
  const sid = get("sid").value.trim(),
    to = national(get("to").value.trim()),
    from = national(get("from").value.trim());
  const warning = get("error");
  warning.textContent = "";
  if (!/^[a-zA-Z0-9_-]{1,100}$/.test(sid)) {
    warning.textContent = "Check the Account SID in Exotel’s API settings.";
    return;
  }
  if (!from || !to || to === from) {
    warning.textContent =
      "Use two different Indian numbers with the area code for a landline.";
    return;
  }
  try {
    const key = await crypto.subtle.importKey(
      "raw",
      bytes(get("secret").value.trim()),
      { name: "HMAC", hash: "SHA-256" },
      false,
      ["sign"],
    );
    get("secret").value = "";
    async function tag(input) {
      const result = await crypto.subtle.sign("HMAC", key, bytes(input));
      return Array.from(new Uint8Array(result), (x) =>
        x.toString(16).padStart(2, "0"),
      ).join("");
    }
    if ((await tag("check|" + location.origin)) !== form.dataset.check) {
      warning.textContent =
        "Use this service’s MEDIVO_SETUP_KEY on its original Render address.";
      return;
    }
    const token = await tag("exotel|" + sid + "|" + to + "|" + from);
    const code = parseInt((await tag("demo|1042")).slice(0, 8), 16) % 1000000;
    get("url").value = location.origin + "/voice/incoming/" + token;
    get("pin").textContent = String(code).padStart(6, "0");
    get("pin").hidden = true;
    form.reset();
    form.hidden = true;
    get("result").hidden = false;
    get("copy").focus();
    timer = setTimeout(clearDetails, 300000);
  } catch {
    warning.textContent =
      "Open the HTTPS address in a current browser and try again.";
  }
};
