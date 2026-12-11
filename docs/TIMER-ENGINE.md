# Timer engine — 3.0.0 development checkpoint

Pure normalized registry implemented in timer_engine.py. It accepts structured AMP records in list, pair-list and JSON forms, uses per-device notification identity, maintains a bounded transition journal and persistent snapshot format, computes deadlines independent of sensor timestamp, and tracks inferred expiration, event correlation, acknowledgment and candidate commands. Historical startup rows do not emit alerts. OFF is not proof of physical dismissal. AMP's upstream sensor schedules its notification event in HA; it does not prove audible ringing. Do not expose raw Amazon payloads or account identifiers.

No HA listeners, Store integration, service endpoint or frontend integration are active in this checkpoint. Pause status interpretation and candidate voice phrases are unverified against physical devices; no live command is authorized. Before release, validate installed AMP version, add registry-driven HA adapter with event and state subscriptions and deadline scheduling, persisted alert delivery, command permission checks, safe target metadata, frontend client, diagnostics, privacy validation, native timer/alarm compatibility, and live acceptance. Avoid generic fallback commands and never replay pending commands.

Run python tests/test_timer_engine.py. Automated tests are synthetic only.

## Event-driven adapter checkpoint

The development integration now wires TimerRuntime into Companion setup/unload. It reads AMP entity/device registries, groups structured timer records, subscribes to state and registry changes and AMP notification events, schedules local deadlines, debounces bursts, saves a private HA Store snapshot and provides an administrator-only diagnostics response service. It does not poll Amazon or send any physical commands. Long-downtime expiration alerts are suppressed. No frontend client is wired yet. The HA runtime itself is not live-tested; pure grouping tests use minimal HA stubs. The current public release remains 2.1.0. This branch must not be installed as a release until integrated testing and security review are complete.
