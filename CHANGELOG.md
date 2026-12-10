# Changelog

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

## 1.9.0 — testing candidate

- Approved MIT source license (Dan Upshaw), project credits, third-party notices and explicit nonredistribution consent.

- Optional administrator-only asset status and personal-use download actions; pinned upstream digest checks and no overwrites.
- Native config flow and ESPN connectivity check.
- Single-instance `homestar_companion.espn_request` response action; fixed-host path validation and no redirects.
- Shared 45-second cache, request coalescing, bounded in-flight work and response size; no persistent data.
- Marketplace metadata, translations, validation and manual release preparation. No default catalog submission. Live Home Assistant lifecycle not yet verified.
