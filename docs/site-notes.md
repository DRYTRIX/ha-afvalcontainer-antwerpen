# How afvalcontainer.antwerpen.be works (notes for maintainers)

Observed on **2026-11-19** with unauthenticated requests only, plus the
captured authenticated balance page that the integration was designed from.
Re-check with `scripts/probe` (redacted output) when something breaks.

## Stack

* Laravel + Inertia.js. Every page embeds its page object as HTML-entity
  encoded JSON in `<div id="app" data-page="…">`.
* Asset version seen on the login page: `945201f29f1ef9549c7fd75a7c3a3cea`
  (identical to the captured balance page).
* Routes are exposed through Ziggy (`const Ziggy = {…}` in every page).

## Verified behaviour

| Request | Result |
|---|---|
| `GET /mijn-containers/saldo` without session (HTML) | `302 → /login`, sets `XSRF-TOKEN` + `afvalcontainers-antwerpen-session` (Max-Age 7200, httponly) |
| same with `X-Inertia: true` + current version | **`401`** (no redirect) |
| any page with `X-Inertia` + stale version | **`409`** + `X-Inertia-Location: <same url>` |
| `GET /login` with Inertia headers | `200 application/json`, `X-Inertia: true`, component `auth/Login` |
| `GET /digipolis/individual/redirect` | `302 →` `https://authentication.antwerpen.be/auth/realms/a-profiel/protocol/openid-connect/auth?client_id=slimmeafvalcontainers&…&acr_values=200` |
| Keycloak auth page without SSO session | `200` "Log in bij A-Profiel", sets `KC_AUTH_SESSION_HASH` (path `/auth/realms/a-profiel/`) |

The client's "not logged in" detection therefore uses: HTTP 401/403/419, a
redirect to `/login` or to the SSO host, a final URL other than the requested
page, or an `auth/*` component. A *different* component while a user is still
logged in is reported as a parse error (not a reauth), so a site redesign does
not lock users into a reauth loop.

## SSO

The SSO is **Keycloak** (realm `a-profiel` on `authentication.antwerpen.be`),
not a cookie on the app domain. Keycloak keeps its SSO session in
`KEYCLOAK_IDENTITY` / `KEYCLOAK_SESSION` / `AUTH_SESSION_ID`, which are
host-only cookies for `authentication.antwerpen.be`, path
`/auth/realms/a-profiel/`. A "Copy as cURL" of the saldo request does **not**
contain them (different host). `dgp.auth.ssokey` (`.antwerpen.be`) is still
accepted and sent if present, but it was not observed during this check.

**Silent re-login: verified 2026-11-20** with only `KEYCLOAK_IDENTITY`,
`KEYCLOAK_SESSION`, `AUTH_SESSION_ID` and `dgp.auth.ssokey` (no app session cookie):
the flow returned to the app and the balance page loaded. Lifetimes seen right after a
login: `KEYCLOAK_SESSION` 12 h (= Keycloak *SSO Session Max*), `KEYCLOAK_IDENTITY` and
`AUTH_SESSION_ID` browser-session cookies. So silent re-login works for at most ~12 h after
the itsme login; the SSO idle timeout is still unknown. A cookie-editor export only lists
the `KEYCLOAK_*` cookies on a page under `/auth/realms/a-profiel/`.

Original note: the flow
`/digipolis/individual/redirect → Keycloak auth → /digipolis/individual/callback`
creates a new app session without user interaction *if* Keycloak still has a
valid SSO session cookie in our jar. That only happens when the user pasted the
Keycloak cookies (cookie-editor JSON export of `authentication.antwerpen.be`)
and the Keycloak SSO session has not yet idled out (typically much shorter than
days). In practice the integration relies on **polling every ≤ 90 min**: each
response renews the 2 h sliding app session, so the session only dies when HA
is off (or the site is down) for more than ~2 h, or when the site ends sessions
server-side.

**Observed 2026-11-20:** with a real account the session ended overnight while HA was
polling every 30 min. Not yet known whether that is an absolute session limit (app or
Keycloak token lifetime) or an outage longer than 2 h. Since 0.1.2 the coordinator logs the
timing of every session loss to tell these apart.

**Observed 2026-11-20 (0.1.2 timing log):** after a fresh paste the session died
**exactly 2 h 00 m** after login, while polling every 30 min (last successful poll
30 min earlier). The client does store and send the renewed cookie (covered by tests), so the
site enforces a **~2 h limit from login that polling does not extend**. The "sliding session"
assumption above is wrong. Silent SSO failed at that moment. The log does not say whether
Keycloak cookies were missing or the Keycloak SSO session had idled out (the Keycloak default
*SSO Session Idle* is 30 min, and polling never touches Keycloak). Since the next release the
warning names where the SSO flow ended and which SSO cookies were available.

To verify, run `scripts/probe --sso` with a cookie-editor export that includes
the `authentication.antwerpen.be` cookies.

## Verified with a real account (2026-11-20, `scripts/probe`)

* `props.auth.user`: `email`, `first_name`, `last_name`, `full_name`, `telephone`,
  `company_name`, `company_type`, `type`. No numeric id; the hashed email is the unique id.
* Balance page props: `balance.current_amount` (float), `balance.minimum_amount` (int),
  `invoicesUrl`, `features`, `historyRows` (`id`, `date`, `date_sort_value`, `service`,
  `location`, `weight`, `amount`, `containerNumber`, `orderId`), `historyColumns`,
  `serviceOptions`, `locationOptions`, `supported_fractions` (key → label).
  Service labels seen: `Lediging`, `Leveren`, `Provisie`.
* `/mijn-containers/containers` (`survey/containers/Index`): `addresses[]` with `id`, `label`
  and only **counts** per address (`containers.total`, …). Container details are expected on
  `/mijn-containers/containers/{id}` (Ziggy `linked-address.show`); its shape is not yet seen.
* `/mijn-containers/saldo/export`: `200 text/csv` attachment, `;`-separated, starts with
  `Datum;`. Same data as `historyRows`, so not used.
* Cookies: the app sets only `afvalcontainers-antwerpen-session` and `XSRF-TOKEN`
  (Max-Age 7200). **No Laravel remember-me cookie.** `dgp.auth.ssokey` on `.antwerpen.be`
  lives ~6 months, but on its own it does **not** give a silent re-login.

## Not verified (needs an account)

* Exact shape of `props.auth.user` (the parser accepts `email`/`id` and
  `first_name`/`firstName`/`name`).
* `/mijn-containers` and `/mijn-containers/containers`: used best-effort for
  container fraction/volume, at most once per 24 h. Failures are ignored.
* `/mijn-containers/saldo/export`: not used. `scripts/probe` prints its
  status, content type and size so it can be evaluated later.

## Other routes (Ziggy, 2026-11)

`survey.my-containers.index` `/mijn-containers`, `…containers.index`
`/mijn-containers/containers`, `…linked-address.show`
`/mijn-containers/containers/{linkedAddress}`, `…balance.index`
`/mijn-containers/saldo`, `…balance.report.show` `/mijn-containers/saldo/export`,
`…balance.top-up.index` `/mijn-containers/saldo/aanvullen`, `login` `/login`,
`logout` `POST /logout`, `digipolis.redirect.individual`
`/digipolis/individual/redirect`, `digipolis.callback.individual`
`/digipolis/individual/callback`. The integration only ever sends `GET`
requests.

## 2026-12-26: login chain and cookie lifetimes (browser HAR, values not kept)

A full login seen in a Firefox HAR, from the ACM return to the balance page:

| Cookie | Set by | Lifetime |
|---|---|---|
| `vo-session` | authenticatie.vlaanderen.be (`Domain=vlaanderen.be`) | 30 min |
| `vo-last-identified-app` | idem | 2 h |
| `KEYCLOAK_SESSION` (realm `acm-burger`) | authentication.antwerpen.be | 10 h |
| `KEYCLOAK_SESSION` (realm `a-profiel`, `Path=/auth/realms/a-profiel/`) | idem | **12 h**: SSO Session Max |
| `KEYCLOAK_IDENTITY` (both realms) | idem | browser session (no Max-Age) |
| `afvalcontainers-antwerpen-session`, `XSRF-TOKEN` | the app (host-only) | 2 h, re-sent on every response |

Chain: `eai/authorise` → `op/v1/auth` → `acm-burger` broker (first/post broker login) →
`a-profiel` broker → `/digipolis/individual/callback` → `/mijn-containers`.

Consequences:
- The app cookie's Max-Age slides, yet the session died at exactly 2 h while polling every
  30 min (2026-11-20). So the app ends the login itself after ~2 h.
- Keycloak's SSO Session Idle is not visible from outside. Its default is 30 min, and the
  silent SSO failed after 2 h without any Keycloak traffic. So the integration now touches the SSO
  every 20 min (keepalive), which also gives a new app session each time.
- The hard limit is the 12 h `KEYCLOAK_SESSION` Max-Age. Past it, only a new itsme/eID login helps,
  hence the offline mode.
- Unverified: whether `/digipolis/individual/redirect` behaves the same when the app session
  is still valid (the keepalive does this). Check the log for "SSO keepalive stops".

