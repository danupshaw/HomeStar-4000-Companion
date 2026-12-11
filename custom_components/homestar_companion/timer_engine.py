"""Pure Alexa timer reconciliation. No HA or Amazon I/O. Epoch times in ms."""
from __future__ import annotations
from copy import deepcopy
import json
import math

SCHEMA = 1
COMMAND_TIMEOUT_MS = 120_000
HISTORY_LIMIT = 32
RETENTION_MS = 7 * 86_400_000
MAX_RECORDS = 1000

def integer(value):
    if isinstance(value, bool):
        return None
    try:
        n = float(value)
        return int(n) if math.isfinite(n) and n.is_integer() else None
    except (ValueError, TypeError, OverflowError):
        return None

def epoch(value):
    n = integer(value)
    return n if n is not None and 946684800000 <= n <= 4102444800000 else None

def duration(value):
    n = integer(value)
    return n if n is not None and 0 <= n <= 604800000 else None

def unpack(value):
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except (ValueError, TypeError):
            return []
    if not isinstance(value, (list, tuple)):
        return []
    # AMP versions expose either records or (sort key, record) pairs.
    return [x if isinstance(x, dict) else x[1] for x in value
            if isinstance(x, dict) or isinstance(x, (list, tuple))
            and len(x) == 2 and isinstance(x[1], dict)]

def normalize(raw):
    if not isinstance(raw, dict) or raw.get("type") != "Timer":
        return None
    identifier = raw.get("id") or raw.get("notificationIndex")
    if not isinstance(identifier, str) or not identifier or len(identifier) > 512:
        return None
    label = raw.get("timerLabel")
    return {
        "notification_id": identifier,
        "notification_index": raw.get("notificationIndex") if isinstance(raw.get("notificationIndex"), str) else None,
        "label": label[:120] if isinstance(label, str) else None,
        "deadline": epoch(raw.get("triggerTime")),
        "remaining_ms": duration(raw.get("remainingTime")),
        "original_ms": duration(raw.get("originalDurationInMillis")),
        "created": epoch(raw.get("createdDate")),
        "updated": epoch(raw.get("lastUpdatedDate")),
        "status": str(raw.get("status") or "").upper()[:32],
        "version": integer(raw.get("version")),
        "instance_state": str(raw.get("instanceState"))[:64] if raw.get("instanceState") is not None else None,
        "primary_device_state": str(raw.get("primaryDeviceState"))[:64] if raw.get("primaryDeviceState") is not None else None,
        "last_occurrence": epoch(raw.get("lastOccurrenceTimeInMilli")),
        "last_trigger": epoch(raw.get("lastTriggerTimeInUtc")),
    }

def records(attributes):
    result = {}
    for raw in unpack(attributes.get("sorted_all")) + unpack(attributes.get("sorted_active")):
        row = normalize(raw)
        if not row:
            continue
        old = result.get(row["notification_id"])
        rank = lambda r: (r["updated"] or 0, r["version"] if r["version"] is not None else -1)
        if old is None or rank(row) > rank(old):
            result[row["notification_id"]] = row
    return list(result.values())

def phrase_duration(ms):
    if not isinstance(ms, int) or ms <= 0 or ms % 1000:
        raise ValueError("Original whole-second duration unavailable")
    seconds = ms // 1000
    parts = []
    for value, unit in ((seconds // 3600, "hour"), ((seconds // 60) % 60, "minute"), (seconds % 60, "second")):
        if value:
            parts.append(f"{value} {unit}" + ("" if value == 1 else "s"))
    return " and ".join(parts)

def command_phrase(timer, others, action, style="duration_device"):
    """Candidate voice phrases, not evidence of supported physical commands."""
    if action not in {"pause", "resume", "cancel", "stop"}:
        raise ValueError("Unsupported action")
    if style not in {"duration_device", "label_device", "duration", "label"}:
        raise ValueError("Unsupported command style")
    use_label = style.startswith("label")
    label = timer.get("label")
    peers = [x for x in others if x["device_id"] == timer["device_id"]
             and x["key"] != timer["key"] and x["state"] not in {"historical", "cleared"}]
    if use_label:
        if not label or any((p.get("label") or "").casefold() == label.casefold() for p in peers):
            raise ValueError("Timer label missing or ambiguous")
        ident = label
    else:
        original = timer.get("original_ms")
        if any(p.get("original_ms") == original or p.get("original_ms") is None for p in peers):
            raise ValueError("Timer duration ambiguous")
        ident = phrase_duration(original)
    name = timer.get("alexa_name")
    if style.endswith("_device") and not name:
        raise ValueError("Verified Alexa device name unavailable")
    return f"{action.capitalize()} {ident} timer" + (f" on {name}" if style.endswith("_device") else "")

class TimerRegistry:
    def __init__(self, snapshot=None):
        if snapshot is not None and snapshot.get("schema") != SCHEMA:
            raise ValueError("Unsupported timer registry schema")
        self.timers = deepcopy((snapshot or {}).get("timers", {}))
        self.alerts = []
        # Pending calls are not replayed on restart.
        for timer in self.timers.values():
            if timer.get("command", {}).get("status") in {"submitted", "awaiting_confirmation"}:
                timer["command"]["status"] = "ambiguous"
                timer["uncertain"] = True

    def snapshot(self):
        return {"schema": SCHEMA, "timers": deepcopy(self.timers)}

    def transition(self, t, state, now, reason):
        if t.get("state") != state:
            t["state"] = state
            history = t.setdefault("history", [])
            history.append({"time": now, "state": state, "reason": reason})
            del history[:-HISTORY_LIMIT]

    def reconcile(self, device_id, sensor_id, player_id, alexa_name, attributes, now, available=True):
        if not device_id or not sensor_id:
            raise ValueError("Persistent device and current sensor required")
        existing = [t for t in self.timers.values() if t["device_id"] == device_id]
        if not available:
            for t in existing:
                t["uncertain"] = True
            return
        # Absence of structured attributes is not an authoritative empty queue.
        if not any(k in attributes for k in ("sorted_all", "sorted_active")):
            for t in existing:
                t["uncertain"] = True
            return
        seen = set()
        for row in records(attributes):
            key = json.dumps([device_id, row["notification_id"]], separators=(",", ":"))
            seen.add(key)
            t = self.timers.get(key)
            new = t is None
            if new:
                t = {"key": key, "device_id": device_id, "observed_active": False,
                     "alert_deadline": None, "acknowledged": False, "uncertain": False,
                     "history": [], "command": {}, "event_arrival": None}
                self.timers[key] = t
            # A late/duplicate snapshot cannot overwrite a newer record.
            if not new and (row["updated"] or 0, row["version"] if row["version"] is not None else -1) < (t.get("updated") or 0, t.get("version") if t.get("version") is not None else -1):
                continue
            old_deadline = t.get("deadline")
            old_state = t.get("state")
            t.update(row, sensor_id=sensor_id, player_id=player_id, alexa_name=alexa_name,
                     synced=now, uncertain=False)
            if t["status"] == "ON" and t["deadline"] and t["deadline"] > now:
                t["observed_active"] = True
                if old_deadline != t["deadline"]:
                    t["acknowledged"] = False
                self.transition(t, "counting_down", now, "reported future deadline")
            elif t["status"] == "ON" and t["deadline"] and t["deadline"] <= now:
                if t["observed_active"] and old_state not in {"paused", "cleared"}:
                    self.expire(t, now)
                else:
                    self.transition(t, "historical", now, "past record without observed countdown")
            elif t["status"] in {"PAUSED", "PAUSE"}:
                self.transition(t, "paused", now, "explicit reported pause status")
            elif t["status"] == "OFF":
                self.transition(t, "cleared", now, "reported OFF; cause not established")
            else:
                t["uncertain"] = True
                self.transition(t, "uncertain", now, "unsupported or incomplete provider state")
            cmd = t["command"]
            if cmd.get("status") == "awaiting_confirmation":
                action = cmd["action"]
                # Require a newer provider record, not merely a matching old status.
                baseline = cmd["baseline"]
                rank = (t.get("updated") or 0, t.get("version") if t.get("version") is not None else -1)
                if rank > tuple(baseline):
                    if action == "pause" and t["state"] == "paused" or action == "resume" and t["state"] == "counting_down":
                        cmd["status"] = "confirmed"
                    elif action in {"cancel", "stop"} and t["status"] == "OFF":
                        # OFF is evidence of cleared state, not proof of cause or audible dismissal.
                        cmd["status"] = "ambiguous"
                        cmd["detail"] = "Provider reports OFF; physical action/cause not confirmed"
        for t in existing:
            if t["key"] not in seen:
                t["uncertain"] = True
        self.prune(now)

    def expire(self, timer, now):
        deadline = timer.get("deadline")
        if not deadline or not timer.get("observed_active") or timer.get("state") in {"paused", "cleared", "historical"}:
            return
        self.transition(timer, "expired_inferred", now, "local deadline")
        if timer.get("alert_deadline") != deadline:
            timer["alert_deadline"] = deadline
            timer["acknowledged"] = False
            self.alerts.append({"key": timer["key"], "deadline": deadline, "uncertain": timer.get("uncertain", False)})

    def tick(self, now):
        for t in self.timers.values():
            cmd = t.get("command", {})
            if cmd.get("status") in {"submitted", "awaiting_confirmation"} and now >= cmd["sent"] + COMMAND_TIMEOUT_MS:
                cmd["status"] = "timed_out"
                t["uncertain"] = True
            if t.get("state") == "counting_down" and t.get("deadline") and now >= t["deadline"]:
                if cmd.get("status") in {"submitted", "awaiting_confirmation"}:
                    t["uncertain"] = True
                self.expire(t, now)
        self.prune(now)

    def event(self, device_id, raw, now):
        rows = unpack([raw])
        row = normalize(rows[0]) if rows else None
        if not row:
            return False
        key = json.dumps([device_id, row["notification_id"]], separators=(",", ":"))
        t = self.timers.get(key)
        if not t or row["deadline"] != t.get("deadline"):
            return False
        if t.get("event_deadline") == row["deadline"]:
            return True
        t["event_deadline"] = row["deadline"]
        t["event_arrival"] = now
        t["event_delay_ms"] = now - row["deadline"] if row["deadline"] else None
        # AMP schedules this callback from its own timestamp; it cannot confirm ringing.
        t["notification_observed"] = True
        return True

    def acknowledge(self, key):
        t = self.timers[key]
        if t.get("alert_deadline") is None:
            raise ValueError("No expiration alert to acknowledge")
        t["acknowledged"] = True

    def begin_command(self, key, action, now, style="duration_device"):
        t = self.timers[key]
        if t.get("uncertain") or not t.get("player_id"):
            raise ValueError("Timer or target is uncertain")
        if t.get("command", {}).get("status") in {"submitted", "awaiting_confirmation"}:
            raise ValueError("Command pending")
        allowed = {"counting_down": {"pause", "cancel"}, "paused": {"resume", "cancel"}, "expired_inferred": {"stop"}}
        if action not in allowed.get(t.get("state"), set()):
            raise ValueError("Command not appropriate for state")
        phrase = command_phrase(t, self.timers.values(), action, style)
        t["command"] = {"action": action, "status": "submitted", "sent": now, "phrase": phrase,
                        "baseline": [t.get("updated") or 0, t.get("version") if t.get("version") is not None else -1]}
        return {"entity_id": t["player_id"], "media_content_type": "custom", "media_content_id": phrase}

    def delivery(self, key, accepted):
        cmd = self.timers[key]["command"]
        if cmd.get("status") == "submitted":
            cmd["status"] = "awaiting_confirmation" if accepted else "failed"

    def prune(self, now):
        # Never remove a currently counting/paused timer merely to meet a history cap.
        terminal = sorted((t for t in self.timers.values() if t.get("state") in {"cleared", "historical"} or t.get("state") == "expired_inferred" and t.get("acknowledged")), key=lambda t: t.get("synced", 0))
        for t in terminal:
            if now - t.get("synced", now) > RETENTION_MS or len(self.timers) > MAX_RECORDS:
                del self.timers[t["key"]]
