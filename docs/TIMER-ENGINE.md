# Timer engine — 3.0.0 development checkpoint

Pure normalized registry implemented in timer_engine.py. It accepts structured AMP records in list, pair-list and JSON forms, uses per-device notification identity, maintains a bounded transition journal and persistent snapshot format, computes deadlines independent of sensor timestamp, and tracks inferred expiration, event correlation, acknowledgment and candidate commands. Historical startup rows do not emit alerts. OFF is not proof of physical dismissal. AMP's upstream sensor schedules its notification event in HA; it does not prove audible ringing. Do not expose raw Amazon payloads or account identifiers.

No HA listeners, Store integration, service endpoint or frontend integration are active in this checkpoint. Pause status interpretation and candidate voice phrases are unverified against physical devices; no live command is authorized. Before release, validate installed AMP version, add registry-driven HA adapter with event and state subscriptions and deadline scheduling, persisted alert delivery, command permission checks, safe target metadata, frontend client, diagnostics, privacy validation, native timer/alarm compatibility, and live acceptance. Avoid generic fallback commands and never replay pending commands.

Run python tests/test_timer_engine.py. Automated tests are synthetic only.
