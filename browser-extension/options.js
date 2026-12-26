const $ = (id) => document.getElementById(id);
const MESSAGES = {
  not_configured: "Save the webhook URL first.",
  not_logged_in: "Log in on afvalcontainer.antwerpen.be first.",
  no_session_cookie: "No session cookie: log in on afvalcontainer.antwerpen.be first.",
  wrong_account: "These cookies belong to a different account than the one in Home Assistant.",
  cannot_connect: "Home Assistant could not reach afvalcontainer.antwerpen.be.",
  unknown: "Home Assistant does not know this webhook: copy the URL again.",
};

function describe(result) {
  if (!result) return "";
  const when = result.at ? ` (${new Date(result.at).toLocaleString()})` : "";
  if (result.ok) {
    return (result.changed === false ? "Already up to date" : "Sent: Home Assistant is logged in") + when;
  }
  return `Failed: ${MESSAGES[result.error] || result.error || `HTTP ${result.status}`}${when}`;
}

async function load() {
  const { webhookUrl, lastResult } = await chrome.storage.local.get(["webhookUrl", "lastResult"]);
  $("url").value = webhookUrl || "";
  $("status").textContent = describe(lastResult);
}

$("save").addEventListener("click", async () => {
  let url;
  try {
    url = new URL($("url").value.trim());
  } catch {
    $("status").textContent = "That is not a valid URL.";
    return;
  }
  // Ask for access to your Home Assistant only (needed to post to it).
  const granted = await chrome.permissions.request({
    origins: [
      `${url.origin}/*`,
      "https://afvalcontainer.antwerpen.be/*",
      "https://authentication.antwerpen.be/*",
    ],
  });
  if (!granted) {
    $("status").textContent = "Permission refused: the extension cannot reach Home Assistant.";
    return;
  }
  await chrome.storage.local.set({ webhookUrl: url.href });
  $("status").textContent = "Saved.";
});

$("send").addEventListener("click", async () => {
  $("status").textContent = "Sending…";
  $("status").textContent = describe(
    { ...(await chrome.runtime.sendMessage("send-now")), at: new Date().toISOString() },
  );
});

load();
