# v2.0.0 candidate verification

Python compilation: PASS. Network-free unit tests (3 cases): PASS. Tests cover allowed paths and rejection of malformed/host-injection paths; concurrent same-path requests and cache expiry; rejection of redirects, failed responses, invalid JSON, non-object and oversized payloads; unload cache clearing. The test client is mocked and does not contact ESPN or instantiate HA. Home Assistant package is not installed in the local development runtime, so actual manifest validation, config flow, response action, integration lifecycle, permissions and Marketplace update must be verified. HACS/hassfest workflows are configured but results not assumed. No changes to live HA.

Additional network-free asset tests (3): PASS; consent, existing-file/alias preservation, status, checksum and signature rejection, redirects, size limits, symlink rejection and retry. No real font/GIF downloads; actual HA admin action registration and local filesystem/network behavior need live validation.

## Numbered release preparation — December 10, 2026

- Corrected candidate validation run 48600358024 passed HACS, hassfest and backend tests. Live candidate setup and ESPN response passed. Version-only application change; no data migration.
- Owner requested Marketplace upgrade; numbered prerelease will be published only after a fresh validation of this commit. Stable promotion requires live numbered update and preference preservation verification. Non-admin testing deferred; fresh missing-file download unverified; asset permission uncertainty disclosed; history review targeted, not exhaustive. No default catalog submission.

## v2.1.0

Version-only bump, no backend or asset changes. Existing 2.0.0 stable promotion succeeded. Fresh HACS, hassfest, unit and compilation validation required before automated publication. Live numbered upgrade remains pending.
