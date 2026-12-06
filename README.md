# HomeStar Companion

<img src="custom_components/homestar_companion/brand/icon.png" width="120" alt="The Home Channel">

An optional backend integration for [HomeStar 4000+](https://github.com/danupshaw/HomeStar-4000). It provides a restricted ESPN relay and a bounded shared in-memory cache, eliminating browser CORS problems where HA can reach ESPN. HomeStar itself remains fully optional and separate; no external server, Docker, API key or subscription is required.

> **v2.0.0 release candidate.** Network-free relay tests pass. Real Home Assistant lifecycle, install/update and live ESPN access need verification before a stable release. This repository is not in the default Marketplace catalog.

[![Open in Home Assistant Marketplace](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=danupshaw&repository=HomeStar-4000-Companion&category=integration)

## Install (HA 2026.11 or later)

1. Open the Marketplace link, or Settings → Marketplace → Add from link and enter `https://github.com/danupshaw/HomeStar-4000-Companion`; choose Integration if prompted. Until a stable release exists, use only a backed-up test installation.
2. Install. Open Settings → Devices & services → Add integration → **HomeStar Companion**. Follow the one-step setup and connection test. No YAML edits.
3. Refresh the HomeStar dashboard. Its sports engine detects the Companion action and prefers it. Existing `rest_command.homestar_espn` remains available as a fallback. Do not delete your working legacy relay until the Companion is verified. Updates/removal of loaded custom integrations may require a restart; follow the Marketplace prompt.

[![Configure HomeStar Companion](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=homestar_companion)

For a manual test install, copy the `custom_components/homestar_companion` folder into HA's `config/custom_components/`, restart HA and add the integration through the UI. No additional dependencies are installed beyond HA's libraries.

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

`python -m unittest discover -s tests -v` tests path validation, response bounds, caching and coalescing without external requests. Home Assistant integration tests and live install acceptance remain required. See [CHANGELOG.md](CHANGELOG.md), [SECURITY.md](SECURITY.md) and [ROADMAP.md](ROADMAP.md). The proposed MIT source license requires owner approval; [proposed text](docs/PROPOSED-LICENSE.txt). Artwork and third-party marks are excluded. This is an independent community project, not affiliated with ESPN or Home Assistant.
