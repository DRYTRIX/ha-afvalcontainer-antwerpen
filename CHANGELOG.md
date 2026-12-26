# Changelog

All notable changes to this project are documented here. Versions follow
[SemVer](https://semver.org/).

## [Unreleased]

### Added
- **SSO keepalive**: with the A-profiel SSO cookies pasted, the session is renewed every
  20 minutes through a silent A-profiel login, up to A-profiel's 12 h limit (was: ~2 h).
- **Offline mode**: when the session ends, sensors keep the data of the last sync instead
  of becoming unavailable (also after a restart), a repair asks for new login data and the
  site is checked every 6 hours.
- *Estimated balance* sensor: the balance minus the average emptying cost per day since the
  last sync. *Last sync* sensor (diagnostic) with an `offline` attribute.
- README: weekly "paste new login data" reminder automation.

### Fixed
- "Could not reach afvalcontainer.antwerpen.be:" no longer has an empty reason on a timeout.
- After a restart, the session-loss warning shows the real "Last successful update"
  instead of "unknown".

### Changed
- When silent SSO fails, the warning and the diagnostics say where the flow ended
  (A-profiel login page or `/login`) and which SSO cookies were available (names only).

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

[0.1.2]: https://github.com/DRYTRIX/ha-afvalcontainer-antwerpen/releases/tag/v0.1.2
[0.1.1]: https://github.com/DRYTRIX/ha-afvalcontainer-antwerpen/releases/tag/v0.1.1
[0.1.0]: https://github.com/DRYTRIX/ha-afvalcontainer-antwerpen/releases/tag/v0.1.0
