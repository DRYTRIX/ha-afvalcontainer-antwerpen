<img src="custom_components/afvalcontainer_antwerpen/brand/icon.png" alt="" width="96" align="right">

# Afvalcontainer Antwerpen for Home Assistant

[![HACS Custom](https://img.shields.io/badge/HACS-Custom-41BDF5.svg)](https://hacs.xyz/)
[![Validate](https://github.com/DRYTRIX/ha-afvalcontainer-antwerpen/actions/workflows/validate.yml/badge.svg)](https://github.com/DRYTRIX/ha-afvalcontainer-antwerpen/actions/workflows/validate.yml)
[![Tests](https://github.com/DRYTRIX/ha-afvalcontainer-antwerpen/actions/workflows/tests.yml/badge.svg)](https://github.com/DRYTRIX/ha-afvalcontainer-antwerpen/actions/workflows/tests.yml)
[![Website](https://img.shields.io/badge/Website-homeassistant.drytrix.com-156AAE.svg)](https://homeassistant.drytrix.com/nl/afvalcontainer-antwerpen)

Shows the **diftar balance** and **emptying history** of your weighed residual-waste
container(s) from [afvalcontainer.antwerpen.be](https://afvalcontainer.antwerpen.be/mijn-containers/saldo)
in Home Assistant: balance, a low-balance alert, the last emptying with weight and cost,
weight and cost totals per month and year, and events you can automate on
("container emptied: 8.5 kg, € 1.65").

Setup happens entirely in the UI. No YAML is needed.

![Entities](docs/screenshots/entities.png)

> [!WARNING]
> **Unofficial.** This integration is not made, supported or endorsed by Stad Antwerpen or
> Digipolis. There is no public API: the integration reads the same pages your browser does,
> so it **may break when the website changes**. Do not contact the city about this integration.

## Contents

- [What you get](#what-you-get)
- [Installation](#installation)
- [Get your login data](#get-your-login-data)
  ([or let the browser extension do it](#automatic-browser-extension-no-more-copying))
- [Configuration](#configuration)
- [Entities](#entities)
- [Events and automations](#events-and-automations)
- [Dashboard example](#dashboard-example)
- [Troubleshooting](#troubleshooting)
- [Privacy](#privacy)
- [Development](#development)

## What you get

- One device per account, with balance, minimum balance and a low-balance problem sensor
- Last emptying (date, weight, cost), totals for this month and this year, number of emptyings
- Last top-up ("provisie") and a diagnostic history sensor
- Per-container sensors when your account has more than one container
- Events `afvalcontainer_antwerpen_new_emptying` / `afvalcontainer_antwerpen_new_topup`, also
  available as **device triggers** ("When a new emptying is registered")
- A refresh button, diagnostics download (personal data redacted), Dutch and English UI

## Installation

### HACS (recommended)

1. Click this button to add the repository to HACS:

   [![Open your Home Assistant instance and open a repository inside the Home Assistant Community Store.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=DRYTRIX&repository=ha-afvalcontainer-antwerpen&category=integration)

   Or add it by hand: HACS → ⋮ → **Custom repositories** → URL
   `https://github.com/DRYTRIX/ha-afvalcontainer-antwerpen`, type **Integration**.
2. Search for **Afvalcontainer Antwerpen** in HACS and click **Download**.
3. **Restart Home Assistant.**
4. Add the integration:

   [![Open your Home Assistant instance and start setting up a new integration.](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=afvalcontainer_antwerpen)

   Or go to Settings → Devices & services → **Add integration** → "Afvalcontainer Antwerpen".

Requires Home Assistant **2026.3** or newer.

### Manual

Copy `custom_components/afvalcontainer_antwerpen` into the `custom_components` folder of
your Home Assistant configuration and restart.

## Get your login data

The city's login (A-profiel) only offers itsme, eID or a code from the federal app or by SMS,
so Home Assistant cannot log in for you (see [docs/auth-research.md](docs/auth-research.md)).
Instead you log in once in your browser and paste the session into Home Assistant. It takes
about a minute.

![Copy as cURL](docs/screenshots/devtools-copy-curl.png)

### Chrome / Edge / Brave

1. Open <https://afvalcontainer.antwerpen.be/mijn-containers/saldo> and log in. You should see
   your balance.
2. Press **F12** (Mac: **⌥⌘I**) and open the **Network** tab.
3. Reload the page (**F5**).
4. Right-click the first request, called **saldo** → **Copy** → **Copy as cURL (bash)**.
   On Windows "Copy as cURL (cmd)" and "Copy as PowerShell" work too.
5. Paste it into the **Paste your login data** field in Home Assistant.

### Firefox

1. Log in and open the **Saldo** page as above.
2. Press **F12** (Mac: **⌥⌘I**), open **Network**, reload the page.
3. Right-click the **saldo** request → **Copy Value** → **Copy as cURL**
   (or **Copy Request Headers**; both work).
4. Paste into Home Assistant.

### Safari (Mac)

1. Enable the developer tools once: Safari → **Settings** → **Advanced** →
   **Show features for web developers**.
2. Log in and open the **Saldo** page.
3. **Develop** → **Show Web Inspector** → **Network** tab, reload the page.
4. Select the **saldo** request. In **Headers** → **Request**, copy the whole `Cookie:` line,
   or right-click the request → **Copy as cURL**.
5. Paste into Home Assistant.

### Alternatives that also work

- Just the `Cookie:` header value (`afvalcontainers-antwerpen-session=…; XSRF-TOKEN=…`)
- A JSON export from a cookie-editor browser extension, or a `cookies.txt` file

**Optional, fewer re-logins:** also paste the A-profiel login cookies. With those, the
integration logs itself back in when the website session ends, without itsme, for as long
as your A-profiel login is valid (about 12 hours after you logged in). A "Copy as cURL" never
contains them. Use a cookie-editor extension:

1. Log in at afvalcontainer.antwerpen.be.
2. In the same browser, open
   `https://authentication.antwerpen.be/auth/realms/a-profiel/account` (the cookies only show
   up on that path) and **Export → JSON**.
3. Paste that export, optionally followed by the export of afvalcontainer.antwerpen.be,
   into Home Assistant.

Whatever you paste, the integration keeps only `afvalcontainers-antwerpen-session`,
`XSRF-TOKEN`, the site's "remember me" cookie (`remember_web_…`) if it has one, and the
A-profiel SSO cookies (`dgp.auth.ssokey`, `KEYCLOAK_*`, `AUTH_SESSION_ID`). Everything else is thrown away before anything is stored.

![Setup step](docs/screenshots/config-flow.png)

### Automatic: browser extension (no more copying)

After the first setup, the [browser extension](browser-extension/README.md) in this repository
can send every new login to Home Assistant for you: you log in on afvalcontainer.antwerpen.be
with itsme as usual, and half a minute later Home Assistant is logged in again. It reads only
the cookies listed above and sends them only to the webhook URL shown under **Configure**;
Home Assistant checks them against the site and accepts them only for the same account.

## Configuration

**Settings → Devices & services → Afvalcontainer Antwerpen → Configure**:

| Option | Default | Notes |
|---|---|---|
| Update interval | 30 min | 10–90 min. Polling also keeps the 2-hour website session alive, so the maximum is 90. |
| Low balance threshold | site minimum | Empty = use the minimum balance from the site (e.g. € 5). Set e.g. € 10 to be warned earlier. |
| Share anonymous usage statistics | on for new entries | One small message a day, see [Privacy](#privacy). Off for entries that already existed. |

**Reconfigure** (⋮ menu) lets you paste new login data at any time.

## Entities

Entity IDs start with `sensor.afvalcontainer_antwerpen_<first name>_…`.

| Entity | Type | Unit | Notes |
|---|---|---|---|
| Balance | sensor (monetary, total) | € | Attribute `invoices_url`: where you top up / see payments |
| Minimum balance | sensor (diagnostic) | € | Minimum required by the city |
| Estimated balance | sensor (monetary) | € | Equals *Balance* while logged in; while [offline](#when-the-session-ends) it follows each container's emptying rhythm (the usual cost is subtracted on the days an emptying is due), or with less than 3 emptyings per container the average cost per day. Attributes `estimated`, `synced_at`, `method`, `expected_emptyings`, `daily_spend` |
| Last sync | sensor (timestamp, diagnostic) | | Last time data was fetched from the site; attribute `offline` |
| Login valid until | sensor (timestamp, diagnostic) | | Latest end of the current login: 12 h after the paste with the A-profiel SSO cookies, otherwise 2 h; attribute `sso_keepalive` |
| Low balance | binary sensor (problem) | | On when balance < threshold (the estimated balance while offline); attributes `threshold`, `balance`, `estimated` |
| Last emptying | sensor (timestamp) | | Local midnight of the emptying date; attributes `weight_kg`, `cost_eur`, `container` |
| Last emptying weight | sensor (weight) | kg | |
| Last emptying cost | sensor (monetary) | € | |
| Weight this year / this month | sensor (weight, total) | kg | Resets on 1 January / the 1st (`last_reset`) |
| Cost this year / this month | sensor (monetary, total) | € | Sum of emptying costs |
| Projected cost this year | sensor (monetary) | € | Costs so far plus your average daily spend until 31 December |
| Emptyings | calendar | | Every emptying on its date (weight and cost in the description), plus *expected* emptyings for the next 120 days from each container's rhythm |
| Emptyings this year | sensor (total) | | Count |
| Last top-up | sensor (timestamp) | | Attribute `amount_eur` |
| History | sensor (diagnostic) | | Number of history rows; attribute `rows` = last 20 rows (not recorded in history) |
| Last emptying ‹container› | sensor (timestamp) | | Only with 2+ containers |
| Weight this year ‹container› | sensor (weight, total) | kg | Only with 2+ containers |
| Refresh | button (diagnostic) | | Fetch now |

Containers are labelled with fraction/volume when the site provides them, otherwise
with the last 4 digits of the container number (e.g. `…0001`).

Two **long-term statistics** are imported as well: `afvalcontainer_antwerpen:<account>_emptying_weight`
(kg) and `…_emptying_cost` (€). Unlike the sensors they put each emptying on its real date, also
for emptyings that happened while Home Assistant was offline. Add them to a *Statistics graph*
card with period *month* and type *change* for kg or € per month.

### Collection days

The city publishes collection days only through the **Recycle!** app (Fost Plus), not as open
data. Install a Recycle! integration from HACS for the collection calendar and combine it with
this one, for example a reminder the evening before restafval with the expected cost from the
*Emptyings* calendar or *Last emptying cost*.

## Events and automations

When a new history row appears, the integration fires an event **once** (existing history is
not announced at setup, and restarts don't repeat events):

| Event | When | Data |
|---|---|---|
| `afvalcontainer_antwerpen_new_emptying` | a new emptying ("Lediging") | `id`, `date`, `service`, `service_label`, `weight_kg`, `amount_eur`, `cost_eur`, `container`, `location`, `order_id`, `balance_eur`, `device_id`, `config_entry_id` |
| `afvalcontainer_antwerpen_new_topup` | a new top-up ("Provisie") | same fields |

In the automation editor you can use these as **device triggers**: *Device → Afvalcontainer
Antwerpen → "New emptying registered"*.

### Notify when the balance is low

```yaml
alias: Afvalcontainer saldo laag
triggers:
  - trigger: state
    entity_id: binary_sensor.afvalcontainer_antwerpen_jan_low_balance
    to: "on"
actions:
  - action: notify.mobile_app_my_phone
    data:
      title: Afvalcontainer
      message: >
        Saldo is € {{ states('sensor.afvalcontainer_antwerpen_jan_balance') }}.
        Vul aan via {{ state_attr('sensor.afvalcontainer_antwerpen_jan_balance', 'invoices_url') }}
```

### Notify when the container was emptied

```yaml
alias: Afvalcontainer geledigd
triggers:
  - trigger: event
    event_type: afvalcontainer_antwerpen_new_emptying
actions:
  - action: notify.mobile_app_my_phone
    data:
      title: Container geledigd
      message: >
        {{ trigger.event.data.weight_kg }} kg, € {{ '%.2f' | format(trigger.event.data.cost_eur) }}.
        Saldo: € {{ trigger.event.data.balance_eur }}
```

## Dashboard example

![Dashboard](docs/screenshots/dashboard.png)

```yaml
type: vertical-stack
cards:
  - type: entities
    title: Afvalcontainer
    entities:
      - entity: sensor.afvalcontainer_antwerpen_jan_balance
        name: Saldo
      - entity: binary_sensor.afvalcontainer_antwerpen_jan_low_balance
        name: Saldo laag
      - entity: sensor.afvalcontainer_antwerpen_jan_last_emptying
        name: Laatste lediging
        format: date
      - entity: sensor.afvalcontainer_antwerpen_jan_last_emptying_weight
        name: Gewicht
      - entity: sensor.afvalcontainer_antwerpen_jan_weight_this_year
        name: Gewicht dit jaar
      - entity: sensor.afvalcontainer_antwerpen_jan_cost_this_year
        name: Kosten dit jaar
  - type: statistics-graph
    title: Saldo
    entities:
      - sensor.afvalcontainer_antwerpen_jan_balance
    stat_types: [mean]
    period: week
    days_to_show: 90
```

### Remind me to paste new login data

While the session is gone the sensors keep the data of the last sync. This reminds you once
a week; tapping the notification opens the page where you copy fresh login data.

```yaml
alias: Afvalcontainer opnieuw aanmelden
triggers:
  - trigger: time
    at: "19:00:00"
conditions:
  - condition: time
    weekday: sun
  - condition: template
    value_template: >
      {{ state_attr('sensor.afvalcontainer_antwerpen_jan_last_sync', 'offline') }}
actions:
  - action: notify.mobile_app_my_phone
    data:
      title: Afvalcontainer
      message: >
        Laatste synchronisatie
        {{ relative_time(states('sensor.afvalcontainer_antwerpen_jan_last_sync') | as_datetime) }}
        geleden. Geschat saldo: € {{ states('sensor.afvalcontainer_antwerpen_jan_estimated_balance') }}.
      data:
        url: https://afvalcontainer.antwerpen.be/mijn-containers/saldo
        clickAction: https://afvalcontainer.antwerpen.be/mijn-containers/saldo
```

## Troubleshooting

**"Re-authentication required"**: the website session ended. Click **Reconfigure** /
**Re-authenticate** in the repair or on the integration, and paste fresh login data the same
way as during setup.

<a id="when-the-session-ends"></a>
**How often will I need to re-paste?** A login can't last forever; these are the limits
measured on the site (December 2026):

- the website session itself ends **about 2 hours** after login, however often it is used;
- with the **A-profiel SSO cookies** pasted too (`KEYCLOAK_IDENTITY`, `KEYCLOAK_SESSION`,
  see [Get your login data](#get-your-login-data)), the integration renews that session every
  20 minutes through a silent A-profiel login. This works until A-profiel's own limit,
  **12 hours** after you logged in with itsme/eID.

After that the integration goes **offline** instead of failing: all sensors keep the data of
the last sync, *Estimated balance* keeps counting down, a repair asks for new login data and
the site is only checked every 6 hours. Paste fresh login data whenever it suits you (for
example after the [weekly reminder](#remind-me-to-paste-new-login-data)); there is no data
loss, because the site keeps the full history.

Clicking **Afmelden** (log out) on the website also ends the session HA uses; just close the
tab instead.

Each time the session ends, the log has a line like
`Session is no longer valid (HTTP 401; silent SSO failed: ended on the A-profiel login page
(HTTP 200); SSO cookies available: none). Last successful update: 0h 30m ago. Login data
pasted: 2h 00m ago`. Adding that line to an issue helps (it contains no personal data).

**"No afvalcontainer session cookie found"**: you copied a different request or weren't
logged in. Copy the **saldo** request from the Network tab after the balance is visible.

**"Could not read the balance page"**: the website probably changed. Please open an issue
with the [diagnostics](#privacy) file attached.

**Debug logging**: Settings → Devices & services → Afvalcontainer Antwerpen → ⋮ →
**Enable debug logging**.

## Privacy

- Your cookies are stored **only** in Home Assistant's config entry storage
  (`.storage/core.config_entries`), like the credentials of any other integration.
  Only the needed cookies are kept.
- Home Assistant only talks to `afvalcontainer.antwerpen.be` (and, for the silent re-login,
  `authentication.antwerpen.be`), and the integration only reads pages there (no `POST`
  requests, no payments, no changes to your account). The one exception is the anonymous
  install census below, which you can turn off.
- The account is identified by a one-way hash of your e-mail address. The address itself is
  not stored.
- **Download diagnostics** redacts cookies, names, e-mail, phone, addresses, container
  numbers and order IDs, so the file is safe to attach to an issue.

### Anonymous install census

So the maintainer can see roughly how many people use the integration, and on which versions,
it sends one small message a day to `https://analytics.timetracker.drytrix.com/v1/ping`. The
choice is on the setup form (ticked) and under *Configure*. Entries made before this existed
send nothing until you tick it there.

| Sent | Example |
|---|---|
| Random id, made in your Home Assistant, not linked to your account | `3f0c…` |
| Event | `first_seen`, `heartbeat`, `upgraded`, `goodbye` |
| Integration version, Home Assistant version | `0.4.0`, `2026.12` |
| System, processor type, language | `Linux`, `aarch64`, `nl` |
| Number of containers, coarse | `0`, `1`, `2`, `3+` |
| Login state | `active`, `offline` |
| Options in use | `low_balance_threshold`, `sso_keepalive` |

**Never sent**: cookies, name, e-mail, address, container numbers, balance, emptyings,
payments. Turning it off, or deleting the integration, sends one `goodbye` and then nothing.

The receiver looks up your country from the IP address of the message, on the server itself,
and stores only the country. The IP address is not stored.

## Development

See [CONTRIBUTING.md](CONTRIBUTING.md). `scripts/develop --fake` runs a dev Home Assistant
against a local fake of the website, so you don't need an account.

## More Home Assistant integrations

- [Jullix](https://homeassistant.drytrix.com/jullix): solar, battery, grid and EV charger data from your Jullix energy system.
- [Jullix Smappee Connector](https://homeassistant.drytrix.com/jullix-smappee-connector): let Jullix EMS steer a Smappee EV charger.

All of them, with install guides in English, Dutch and French: [homeassistant.drytrix.com](https://homeassistant.drytrix.com/).

## License

[MIT](LICENSE). Not affiliated with Stad Antwerpen, Digipolis or Home Assistant.

---

<p align="center">
  <a href="https://drytrix.com/?utm_source=github&amp;utm_medium=readme&amp;utm_campaign=ha-afvalcontainer-antwerpen">
    <picture>
      <source media="(prefers-color-scheme: dark)" srcset="https://drytrix.com/assets/images/drytrix-logo-dark.svg?v=2">
      <img src="https://drytrix.com/assets/images/drytrix-logo.svg?v=2" alt="DryTrix" height="32">
    </picture>
  </a>
  <br>
  <sub>Made in Belgium by <a href="https://drytrix.com/?utm_source=github&amp;utm_medium=readme&amp;utm_campaign=ha-afvalcontainer-antwerpen">DryTrix</a>: free, open-source software.</sub>
</p>
