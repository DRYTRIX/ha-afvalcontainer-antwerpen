# Changelog

All notable changes to this project are documented here. Versions follow
[SemVer](https://semver.org/).

## [Unreleased]

## [0.4.1] - 2026-12-29

### Changed
- The anonymous install census is now **opt-in**: the box on the setup form is no longer
  ticked, so nothing is sent unless you turn it on.

### Fixed
- Diagnostics now redact the login sync webhook id, so the file is safe to share.

## [0.4.0] - 2026-12-26

### Added
- **Anonymous install census**: one small message a day with the versions, language and a
  coarse container count, never account data. The choice is on the setup form (ticked) and
  under *Configure*. Existing entries send nothing until you turn it on. See *Privacy* in the
  README for every field.
- README links the project website and the other DryTrix Home Assistant integrations.

### Changed
- Test tooling: ruff 0.17.8.

## [0.3.0] - 2026-12-26

### Added
- **Login sync**: a webhook (URL under *Configure*) and a companion browser extension
  (`browser-extension/`, Chrome/Edge/Brave/Firefox) that sends a new login to Home
  Assistant right after you log in on the site. The cookies are checked against the site
  and only accepted for the same account.
- *Emptyings* calendar: past emptyings with weight and cost, plus expected emptyings for
  the next 120 days from each container's rhythm.
- Long-term statistics `…_emptying_weight` and `…_emptying_cost`, with each emptying on its
  real date (also the ones that happened while HA was offline).
- *Projected cost this year* sensor.
- Diagnostics: `renewals`, the number of times the login was renewed through the SSO.
- README: how to get collection days (Recycle! app; the city has no open data for them).

### Fixed
- CI: pin `habluetooth`; 10.x broke the Home Assistant test plugin.

## [0.2.0] - 2026-12-26

### Added
- *Login valid until* sensor (diagnostic): the latest end of the current login, to plan
  the next re-login.
- A repair explains why the login ended and that the data stays visible.
- Diagnostics: `has_keycloak_identity`, `login_valid_until`.
- **SSO keepalive**: with the A-profiel SSO cookies pasted, the session is renewed every
  20 minutes through a silent A-profiel login, up to A-profiel's 12 h limit (was: ~2 h).
- **Offline mode**: when the session ends, sensors keep the data of the last sync instead
  of becoming unavailable (also after a restart), a repair asks for new login data and the
  site is checked every 6 hours.
- *Estimated balance* sensor: the balance minus the average emptying cost per day since the
  last sync. *Last sync* sensor (diagnostic) with an `offline` attribute.
- README: weekly "paste new login data" reminder automation.

### Changed
- *Estimated balance* follows each container's emptying rhythm (the usual cost is
  subtracted on the days an emptying is due) instead of a daily average, when the history
  has 3+ emptyings per container. Attributes `method` and `expected_emptyings`.
- *Low balance* uses the estimated balance while offline, so it can still turn on.
- A container that missed 3+ of its usual emptyings is left out of the estimate.
- Only `KEYCLOAK_IDENTITY` counts as "can be renewed" (12 h); *Login valid until* falls
  back to 2 h after the last renewal once the keepalive has stopped.
- The keepalive resumes when a poll's own silent SSO works again.
- The SSO keepalive gives up only after two refusals in a row, and stays off until new
  login data is pasted instead of retrying after every poll.
- A log line at startup says when the login data has no A-profiel SSO cookies (no
  keepalive, ~2 h session).
- When silent SSO fails, the warning and the diagnostics say where the flow ended
  (A-profiel login page or `/login`) and which SSO cookies were available (names only).

### Fixed
- "Could not reach afvalcontainer.antwerpen.be:" no longer has an empty reason on a timeout.
- After a restart, the session-loss warning shows the real "Last successful update"
  instead of "unknown".

## [0.1.2] - 2026-11-20

### Added
- The Laravel "remember me" cookie (`remember_web_…`) is kept if the site sets one, so the
  site can log the integration back in after the session cookie expired.
- A warning in the log whenever the session ends, with the reason, the result of the silent
  SSO attempt, the time since the last successful update and since the login data was pasted.
  The same timing is in the diagnostics (`session`).
- `scripts/probe` shows cookie lifetimes (no values), including those in a cookie-editor export.

### Fixed
- Container labels (e.g. "Restafval 120 l"): the overview page only has counts, so the
  integration now also reads the page of each linked address, and maps fraction keys such as
  `residual_waste` to their Dutch label.
- Pasting two cookie-editor JSON exports after each other (app site + A-profiel) works.
- `scripts/probe` starts when run directly (it uses the repository virtualenv when the system
  Python has no aiohttp) and prints a clear message instead of a traceback for unusable input.

### Documentation
- Silent re-login through A-profiel is verified with a real account. The README explains how
  to export the A-profiel cookies, so the integration can log itself back in (for up to ~12 h
  after the itsme login).

## [0.1.1] - 2026-11-19

### Changed
- README screenshots now come from a real installation instead of placeholders.

## [0.1.0] - 2026-11-19

First release.

### Added
- UI setup by pasting login data (cURL from Chrome/Firefox/Edge/Safari, Cookie header,
  Firefox request headers, cookie-editor JSON, cookies.txt). Only the needed cookies are kept.
- Reauth and reconfigure flows; options for update interval (10–90 min) and low-balance threshold.
- Session keep-alive: renewed cookies are persisted; silent A-profiel SSO re-login is tried
  before asking to re-authenticate.
- Sensors: balance, minimum balance, last emptying (date/weight/cost), weight and cost this
  month/year, emptyings this year, last top-up, history; per-container sensors for 2+ containers.
- Low-balance binary sensor, refresh button.
- Events `afvalcontainer_antwerpen_new_emptying` / `_new_topup` and matching device triggers.
- Redacted diagnostics, Dutch and English translations, local brand icon.

[0.4.1]: https://github.com/DRYTRIX/ha-afvalcontainer-antwerpen/releases/tag/v0.4.1
[0.4.0]: https://github.com/DRYTRIX/ha-afvalcontainer-antwerpen/releases/tag/v0.4.0
[0.3.0]: https://github.com/DRYTRIX/ha-afvalcontainer-antwerpen/releases/tag/v0.3.0
[0.2.0]: https://github.com/DRYTRIX/ha-afvalcontainer-antwerpen/releases/tag/v0.2.0
[0.1.2]: https://github.com/DRYTRIX/ha-afvalcontainer-antwerpen/releases/tag/v0.1.2
[0.1.1]: https://github.com/DRYTRIX/ha-afvalcontainer-antwerpen/releases/tag/v0.1.1
[0.1.0]: https://github.com/DRYTRIX/ha-afvalcontainer-antwerpen/releases/tag/v0.1.0
