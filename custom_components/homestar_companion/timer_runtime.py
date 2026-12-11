"""Event-driven local HA adapter for the HomeStar Alexa timer registry.

Development checkpoint. No physical timer-control service is registered here.
"""
from __future__ import annotations
from datetime import datetime, timezone
import logging
import time

from homeassistant.const import EVENT_STATE_CHANGED, STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import callback
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.helpers.event import async_call_later, async_track_point_in_utc_time
from homeassistant.helpers.storage import Store

from .timer_engine import TimerRegistry, COMMAND_TIMEOUT_MS, records

_LOGGER = logging.getLogger(__name__)
AMP = "alexa_media"
AMP_EVENT = "alexa_media_notification_event"
STORAGE_KEY = "homestar_companion.timer_registry"
REGISTRY_EVENTS = ("entity_registry_updated", "device_registry_updated")
STARTUP_GRACE_MS = 30_000

def now_ms():
    return int(time.time() * 1000)

def has_timer_records(attributes):
    return any(k in attributes for k in ("sorted_all", "sorted_active"))

def collect_device(device_id, entries, states, devices):
    """Pure device grouping with explicit provider capabilities and no name matching."""
    sensors = []
    players = []
    device = devices.get(device_id)
    if device is None:
        return None
    for entry in entries:
        if entry.device_id != device_id or entry.platform != AMP or entry.disabled_by is not None:
            continue
        state = states.get(entry.entity_id)
        if entry.domain == "media_player" and state is not None and state.state not in (STATE_UNKNOWN, STATE_UNAVAILABLE):
            if int(state.attributes.get("supported_features", 0)) & 512:
                players.append(entry.entity_id)
        if entry.domain == "sensor" and state is not None and state.state not in (STATE_UNKNOWN, STATE_UNAVAILABLE) and has_timer_records(state.attributes):
            rows = records(state.attributes)
            # An empty structured queue cannot identify its type. Retain it only
            # if an explicit timer attribute is present; never infer from its name.
            if rows or "timer" in state.attributes:
                sensors.append((entry.entity_id, state.attributes))
    if not sensors:
        return None
    rows = []
    # Normalize/deduplicate again in TimerRegistry; include both provider lists.
    from .timer_engine import unpack
    for _, attrs in sensors:
        rows.extend(unpack(attrs.get("sorted_all")))
        rows.extend(unpack(attrs.get("sorted_active")))
    return {
        "sensor_id": sensors[0][0],
        "sensor_ids": [s[0] for s in sensors],
        "player_id": players[0] if len(players) == 1 else None,
        # AMP publishes its accountName in device_info.name. Do not use name_by_user.
        "alexa_name": device.name,
        "attributes": {"sorted_all": rows},
    }

class TimerRuntime:
    def __init__(self, hass):
        self.hass = hass
        self.entities = er.async_get(hass)
        self.devices = dr.async_get(hass)
        self.store = Store(hass, 1, STORAGE_KEY, private=True)
        self.registry = TimerRegistry()
        self._unsubs = []
        self._deadline_unsub = None
        self._debounce_unsub = None
        self._stopped = False

    async def async_start(self):
        snapshot = await self.store.async_load()
        if snapshot is not None:
            # Refuse unknown schemas; do not overwrite unreadable existing data.
            self.registry = TimerRegistry(snapshot)
            cutoff = now_ms() - STARTUP_GRACE_MS
            for t in self.registry.timers.values():
                if t.get("state") == "counting_down" and (t.get("deadline") or 0) < cutoff:
                    self.registry.transition(t, "historical", now_ms(), "expired during extended downtime")
                    t["uncertain"] = True
        self._unsubs.append(self.hass.bus.async_listen(EVENT_STATE_CHANGED, self._state_changed))
        for event_type in REGISTRY_EVENTS:
            self._unsubs.append(self.hass.bus.async_listen(event_type, self._registry_changed))
        self._unsubs.append(self.hass.bus.async_listen(AMP_EVENT, self._notification))
        self._scan()

    @callback
    def _state_changed(self, event):
        entity_id = event.data.get("entity_id")
        if not isinstance(entity_id, str) or not entity_id.startswith(("sensor.", "media_player.")):
            return
        entry = self.entities.async_get(entity_id)
        if entry and entry.platform == AMP:
            self._queue_scan()
        elif any(t.get("sensor_id") == entity_id or t.get("player_id") == entity_id for t in self.registry.timers.values()):
            self._queue_scan()

    @callback
    def _registry_changed(self, event):
        self._queue_scan()

    @callback
    def _queue_scan(self):
        if self._stopped or self._debounce_unsub is not None:
            return
        self._debounce_unsub = async_call_later(self.hass, 0.2, self._run_scan)

    @callback
    def _run_scan(self, _):
        self._debounce_unsub = None
        if not self._stopped:
            self._scan()

    @callback
    def _scan(self):
        current = now_ms()
        entries = [e for e in self.entities.entities.values() if e.platform == AMP and e.device_id]
        states = {e.entity_id: self.hass.states.get(e.entity_id) for e in entries}
        known = {t["device_id"] for t in self.registry.timers.values()}
        device_ids = known | {e.device_id for e in entries}
        for device_id in device_ids:
            device = collect_device(device_id, entries, states, self.devices.devices)
            if device is None:
                for timer in self.registry.timers.values():
                    if timer["device_id"] == device_id:
                        timer["uncertain"] = True
                continue
            self.registry.reconcile(device_id, device["sensor_id"], device["player_id"], device["alexa_name"],
                                    device["attributes"], current)
        self.registry.tick(current)
        self._changed()

    @callback
    def _notification(self, event):
        if self._stopped:
            return
        data = event.data
        device = data.get("device")
        sensor_id = device.get("entity_id") if isinstance(device, dict) else None
        entry = self.entities.async_get(sensor_id) if isinstance(sensor_id, str) else None
        if not entry or entry.platform != AMP or not entry.device_id:
            return
        if self.registry.event(entry.device_id, data.get("event"), now_ms()):
            self._changed()

    @callback
    def _changed(self):
        if self._stopped:
            return
        # Persistent alert state is the source of truth; transient internal queue
        # is not a HA notification service and never broadcasts to other users.
        self.registry.alerts.clear()
        self.store.async_delay_save(self.registry.snapshot, 1)
        self._schedule()

    @callback
    def _schedule(self):
        if self._deadline_unsub:
            self._deadline_unsub()
            self._deadline_unsub = None
        deadlines = []
        current = now_ms()
        for t in self.registry.timers.values():
            if t.get("state") == "counting_down" and t.get("deadline"):
                deadlines.append(t["deadline"])
            cmd = t.get("command", {})
            if cmd.get("status") in {"submitted", "awaiting_confirmation"}:
                deadlines.append(cmd["sent"] + COMMAND_TIMEOUT_MS)
        if deadlines:
            deadline = max(current + 1, min(deadlines))
            self._deadline_unsub = async_track_point_in_utc_time(
                self.hass, self._deadline, datetime.fromtimestamp(deadline / 1000, timezone.utc))

    @callback
    def _deadline(self, _):
        self._deadline_unsub = None
        if not self._stopped:
            self.registry.tick(now_ms())
            self._changed()

    def diagnostics(self):
        # Admin-only service. Do not include Amazon account, serial numbers,
        # raw sensor payloads or the provider notification ID in the response.
        visible = []
        for t in self.registry.timers.values():
            visible.append({k: t.get(k) for k in (
                "device_id", "sensor_id", "player_id", "alexa_name", "label",
                "deadline", "original_ms", "remaining_ms", "status", "state",
                "uncertain", "synced", "event_arrival", "event_delay_ms",
                "alert_deadline", "acknowledged", "history")})
        return {"schema": 1, "timers": visible, "commands_enabled": False}

    async def async_stop(self):
        self._stopped = True
        for unsubscribe in self._unsubs:
            unsubscribe()
        self._unsubs.clear()
        for unsubscribe in (self._deadline_unsub, self._debounce_unsub):
            if unsubscribe:
                unsubscribe()
        self._deadline_unsub = self._debounce_unsub = None
        await self.store.async_save(self.registry.snapshot())
