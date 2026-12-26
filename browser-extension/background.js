// Sends the login cookies to your Home Assistant webhook (nowhere else) when a
// new A-profiel login appears, or when you press "Send now".
const APP_URL = "https://afvalcontainer.antwerpen.be/mijn-containers/saldo";
const SSO_URL = "https://authentication.antwerpen.be/auth/realms/a-profiel/";
// The same allow-list as the integration (api.py ALLOWED_COOKIES).
const NAMES = new Set([
  "afvalcontainers-antwerpen-session",
  "XSRF-TOKEN",
  "dgp.auth.ssokey",
  "KEYCLOAK_IDENTITY",
  "KEYCLOAK_IDENTITY_LEGACY",
  "KEYCLOAK_SESSION",
  "KEYCLOAK_SESSION_LEGACY",
  "AUTH_SESSION_ID",
  "AUTH_SESSION_ID_LEGACY",
]);
const REMEMBER = /^remember_[a-z]+_[0-9a-f]{40}$/;

async function collectCookies() {
  const cookies = {};
  for (const url of [APP_URL, SSO_URL]) {
    for (const cookie of await chrome.cookies.getAll({ url })) {
      if (NAMES.has(cookie.name) || REMEMBER.test(cookie.name)) {
        cookies[cookie.name] = cookie.value;
      }
    }
  }
  return cookies;
}

async function send(force) {
  const { webhookUrl, sentIdentity } = await chrome.storage.local.get([
    "webhookUrl",
    "sentIdentity",
  ]);
  if (!webhookUrl) return { ok: false, error: "not_configured" };
  const cookies = await collectCookies();
  if (!cookies["afvalcontainers-antwerpen-session"] && !cookies.KEYCLOAK_IDENTITY) {
    return { ok: false, error: "not_logged_in" };
  }
  if (!force && cookies.KEYCLOAK_IDENTITY && cookies.KEYCLOAK_IDENTITY === sentIdentity) {
    return { ok: true, changed: false };
  }
  let result;
  try {
    const response = await fetch(webhookUrl, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ cookies, force }),
    });
    result = await response.json().catch(() => ({ ok: response.ok }));
    result.status = response.status;
  } catch (err) {
    result = { ok: false, error: String(err) };
  }
  const update = { lastResult: { ...result, at: new Date().toISOString() } };
  if (result.ok) update.sentIdentity = cookies.KEYCLOAK_IDENTITY || null;
  await chrome.storage.local.set(update);
  return result;
}

// A new A-profiel login sets a new KEYCLOAK_IDENTITY; the app session follows a
// moment later (after the redirect back to the site), so wait half a minute.
chrome.cookies.onChanged.addListener(({ cookie, removed }) => {
  if (removed || cookie.name !== "KEYCLOAK_IDENTITY") return;
  if (!cookie.domain.endsWith("authentication.antwerpen.be")) return;
  if (!cookie.path.startsWith("/auth/realms/a-profiel")) return;
  chrome.alarms.create("sync", { delayInMinutes: 0.5 });
});

chrome.alarms.onAlarm.addListener((alarm) => {
  if (alarm.name === "sync") send(false);
});

chrome.runtime.onMessage.addListener((message, _sender, reply) => {
  if (message === "send-now") {
    send(true).then(reply);
    return true; // reply asynchronously
  }
  return false;
});
