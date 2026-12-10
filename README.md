# HomeStar Companion

**Your home information channel.** Created by [Dan Upshaw](https://github.com/danupshaw), developed with OpenAI ChatGPT. [Credits](CREDITS.md).

<img src="custom_components/homestar_companion/brand/icon.png" width="120" alt="The Home Channel">

An optional backend integration for [HomeStar 4000+](https://github.com/danupshaw/HomeStar-4000). It provides a restricted ESPN relay and a bounded shared in-memory cache, eliminating browser CORS problems where HA can reach ESPN. HomeStar itself remains fully optional and separate; no external server, Docker, API key or subscription is required.

> **v2.1.0.** Direct-link Marketplace distribution; no default catalog submission. Live numbered update verification is pending.

## Version 2.1.0

- Version synchronized with HomeStar 4000+ 2.1.0.
- Retains the tested cached ESPN relay and optional consent-protected asset installer unchanged.
- HomeStar's expanded ticker reuses Companion sports data; no new services, configuration entries or migration are required.

Back up Home Assistant before upgrading. Restart if prompted. TeamTracker and legacy ESPN fallbacks remain supported.

## Version 2.0.0

- Provides the optional cached ESPN relay for HomeStar, with restricted endpoints and shared requests.
- Adds administrator-only asset checks and explicitly consented private-use downloads; existing files are preserved and no third-party asset files are included.
- Installs and configures through Home Assistant without YAML. Existing HomeStar settings and fallback sources remain supported.

Back up Home Assistant before upgrading. Restart if prompted. This numbered release is initially a prerelease while the in-place upgrade is verified.

[![Open in Home Assistant Marketplace](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=danupshaw&repository=HomeStar-4000-Companion&category=integration)

> ⚠️ **Important:** This is an independently maintained community project provided without warranty or guaranteed support. Install and use it at your own risk. Please review the Disclaimer, Warranty, and Support section before proceeding.

## Install (HA 2026.11 or later)

1. Open the Marketplace link, or Settings → Marketplace → Add from link and enter `https://github.com/danupshaw/HomeStar-4000-Companion`; choose Integration if prompted. Until a stable release exists, use only a backed-up test installation.
2. Install. Open Settings → Devices & services → Add integration → **HomeStar Companion**. Follow the one-step setup and connection test. No YAML edits.
3. Refresh the HomeStar dashboard. Its sports engine detects the Companion action and prefers it. Existing `rest_command.homestar_espn` remains available as a fallback. Do not delete your working legacy relay until the Companion is verified. Updates/removal of loaded custom integrations may require a restart; follow the Marketplace prompt.

[![Configure HomeStar Companion](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=homestar_companion)

For a manual test install, copy the `custom_components/homestar_companion` folder into HA's `config/custom_components/`, restart HA and add the integration through the UI. No additional dependencies are installed beyond HA's libraries.

## Optional authentic WeatherStar assets

From HomeStar Settings → Optional WeatherStar assets, an HA administrator may check local assets and explicitly opt in to download missing files for private, personal use after reviewing [TWC Classics terms](https://twcclassics.com/downloads.html) and [WS4KP source/credits](https://github.com/netbymatt/ws4kp). Nothing downloads automatically during integration setup. The installer retrieves only pinned upstream GIF/WOFF files, checks each digest, rejects redirects, and preserves existing assets. It is separate from the public software package; no third-party fonts or GIFs are bundled. `asset_status` and `install_assets` are administrator-only response actions; the latter requires `accept_personal_use: true` and an authenticated user. The three compatible WOFF families, 23 weather GIFs and five moon GIFs are stored in HA’s `www/homestar-fonts` and `www/homestar-weather` folders. These folders are served via `/local/`, so do not expose personal-use assets publicly. Refresh the browser to load them. Partial failures can be retried safely. Live missing-file acquisition remains unverified. The optional installer is a user-initiated private-use convenience, not express third-party rights clearance. If upstream downloads move or fail, follow the [manual installation guide](https://github.com/danupshaw/HomeStar-4000/blob/main/docs/WEATHER-ASSETS.md), which links to the original websites and explains local installation. Review the [TWC Classics Terms of Use](https://twcclassics.com/privacy-and-terms.html).

## Verify

Developer Tools → Actions, YAML mode:

```yaml
action: homestar_companion.espn_request
data:
  path: football/nfl/teams/1/schedule
```

The response should contain `status: 200` and a JSON `content` object. Invalid paths or provider failures are reported as errors. The relay does not forward arbitrary URLs. The dashboard falls back to the legacy relay, TeamTracker, or direct ESPN when necessary.

## Security and privacy

Only fixed HTTPS ESPN GET endpoints are supported (allowlisted leagues, directory/team/schedule paths). No redirects, arbitrary headers, HA tokens, household state or user credentials are sent. Network requests use HA's shared aiohttp client, with a bounded response size, timeout, concurrency and queue limit. Identical in-flight requests share work; cached successful results expire after 45 seconds, max 64 entries. Cache is in memory only and removed on unload/restart. Provider failure is surfaced instead of caching an error. ESPN endpoints are unofficial and can change. ESPN sees standard network metadata and requested team/league information.

## Development

`python -m unittest discover -s tests -v` tests path validation, response bounds, caching and coalescing without external requests. Home Assistant integration tests and live install acceptance remain required. See [CHANGELOG.md](CHANGELOG.md), [SECURITY.md](SECURITY.md) and [ROADMAP.md](ROADMAP.md).

## Marketplace update notes

For a Marketplace update, open **Settings → Updates** in Home Assistant and select the pending update. The release summary gives the new version, what changed, and any steps you need to take. Each future Marketplace release will include the same versioned summary in this README.

## ⚠️ Disclaimer, Warranty, and Support

This project is independently developed and maintained on a voluntary basis. It is made available to the community in the hope that others will find it useful.

### No Warranty

This software is provided **"as is" and "as available," without warranty of any kind, either express or implied.** No guarantees are made regarding its functionality, reliability, stability, security, compatibility, performance, or continued development.

Installation and use of this software are entirely at your own risk.

### User Responsibility

By choosing to install or use this software, you assume responsibility for maintaining, troubleshooting, and recovering your own Home Assistant installation.

Users are strongly encouraged to maintain current backups before installing, updating, or modifying this software.

To the fullest extent permitted by applicable law, the developer assumes no responsibility or liability for data loss, system instability, configuration changes, service interruptions, incompatibilities, or other damages resulting from the installation, use, update, or removal of this software.

### Support and Bug Reporting

Bug reports, feature requests, constructive feedback, and community contributions are welcomed and encouraged. Please submit these through the repository's GitHub Issues section.

While I genuinely want to help users resolve problems and improve the software, my availability to provide support is limited by my professional and personal commitments.

Support is provided on a voluntary, best-effort basis. No guarantee is made regarding:

- Responses to reported issues or support requests.
- Timelines for investigating or resolving problems.
- Availability of bug fixes or software updates.
- Compatibility with future Home Assistant releases.
- Continued maintenance or development.
- The ability to repair or restore affected Home Assistant installations.

Users should be prepared to independently troubleshoot and resolve problems that may arise.

I appreciate your understanding, patience, and willingness to contribute to making this project better for everyone.

— Dan Upshaw

Original software is licensed under [MIT](LICENSE), copyright © 2026 Dan Upshaw. See [Credits](CREDITS.md) and [third-party notices](THIRD-PARTY-NOTICES.md). Artwork and third-party marks are excluded. This is an independent community project, not affiliated with ESPN or Home Assistant.
