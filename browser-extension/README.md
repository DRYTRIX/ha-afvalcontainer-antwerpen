# Afvalcontainer Antwerpen → Home Assistant (browser extension)

Sends your login to **your own** Home Assistant right after you log in on
afvalcontainer.antwerpen.be, so a new login no longer means copying cookies.

- Only the cookies the integration needs (the site session and the A-profiel SSO
  cookies) are read, and they are sent only to the webhook URL you enter.
- It sends when A-profiel sets a new login (`KEYCLOAK_IDENTITY`), or when you
  press **Send now**. Home Assistant checks the login against the site and only
  accepts it for the same account.

## Set up

1. In Home Assistant: **Settings → Devices & services → Afvalcontainer Antwerpen →
   Configure**. Copy the webhook URL (keep it secret: anyone with it can send a
   login for your account to HA, but not read anything).
2. Install the extension:
   - **Chrome / Edge / Brave**: `chrome://extensions` → *Developer mode* →
     *Load unpacked* → pick this `browser-extension` folder.
   - **Firefox**: *about:debugging* → *This Firefox* → *Load Temporary Add-on* →
     pick `manifest.json`. A temporary add-on is removed when Firefox restarts;
     to keep it, sign it as an unlisted add-on on addons.mozilla.org
     (`npx web-ext sign --channel=unlisted`), or use Firefox Developer Edition
     with `xpinstall.signatures.required` set to `false`.
3. Click the extension icon, paste the webhook URL, **Save** and allow access to
   your Home Assistant address.
4. Log in on afvalcontainer.antwerpen.be as usual. Half a minute later the popup
   shows *Sent: Home Assistant is logged in*.

Home Assistant must be reachable from the browser at that URL (on your home
network, or from anywhere through Nabu Casa or your own domain).
