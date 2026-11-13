"""Slot engine (pure, offline) — first free posting slot with warm-up pacing.

Pure functions only: `now` is always an explicit parameter (freezetime-style
injection), so behavior is deterministic and unit-testable without mocking
datetime.now.

Semantics (plan Task B, spec §7/§8):
- Slots are local wall-clock "HH:MM" strings; candidates are returned as
  aware datetimes in the timezone of `now` (an aware `now` is expected; a
  naive one is assumed to be system-local).
- A slot is taken when a log entry's `slot_utc` (ISO string, "Z" tolerated)
  equals the candidate converted to UTC and floored to the minute.
- Warm-up applies to days <= `warmup_until` (inclusive local-date
  comparison): only slots[0], at most `warmup_posts_per_day` per day.
  After that: all slots, at most `full_posts_per_day` per day. The cap for
  a candidate day is the one in force ON THAT DAY, counted from the log.
- If every allowed slot of a day is past/taken or the day's cap is spent,
  the search rolls over to the next day's first allowed slot.
"""
import json
import os
from datetime import date, datetime, time, timedelta, timezone


def _parse_slot_utc(value):
    """ISO string -> aware UTC datetime floored to the minute; None if unusable."""
    if not isinstance(value, str):
        return None
    text = value.strip()
    if text.endswith("Z"):  # Python 3.10 fromisoformat rejects "Z"
        text = text[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(text)
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).replace(second=0, microsecond=0)


def _taken_utc(log):
    """Set of floored-to-minute UTC datetimes already recorded in the log."""
    taken = set()
    for entry in log:
        if not isinstance(entry, dict):
            continue
        parsed = _parse_slot_utc(entry.get("slot_utc"))
        if parsed is not None:
            taken.add(parsed)
    return taken


def _posts_on(log, day, local_tz):
    """Number of log entries whose slot_utc falls on local `day`."""
    count = 0
    for entry in log:
        if not isinstance(entry, dict):
            continue
        parsed = _parse_slot_utc(entry.get("slot_utc"))
        if parsed is not None and parsed.astimezone(local_tz).date() == day:
            count += 1
    return count


def next_slot(now: datetime, slots_cfg: dict, log: list[dict]) -> datetime:
    """First free slot datetime >= now on a configured slot.

    `now` should be timezone-aware local time (naive is treated as
    system-local). `slots_cfg` comes from queue/posting_slots.json;
    `log` is the published_log entry list (slot_utc ISO strings).
    Returns the candidate in `now`'s timezone, seconds/micros zeroed.
    """
    if now.tzinfo is None:
        now = now.astimezone()  # assume system-local wall clock
    local_tz = now.tzinfo

    slots = list(slots_cfg.get("slots") or [])
    if not slots:
        raise ValueError("slots_cfg must define at least one 'HH:MM' slot")
    warmup_until = date.fromisoformat(str(slots_cfg["warmup_until"]))
    warmup_cap = int(slots_cfg.get("warmup_posts_per_day", 1))
    full_cap = int(slots_cfg.get("full_posts_per_day", 2))

    taken = _taken_utc(log)
    day = now.date()
    while True:
        in_warmup = day <= warmup_until
        allowed = slots[:1] if in_warmup else slots
        cap = warmup_cap if in_warmup else full_cap
        if cap < 1:
            raise ValueError("posts_per_day must be >= 1")
        if _posts_on(log, day, local_tz) >= cap:
            day += timedelta(days=1)
            continue
        for hhmm in allowed:
            hour, minute = (int(part) for part in hhmm.split(":"))
            candidate = datetime.combine(day, time(hour, minute),
                                         tzinfo=local_tz)
            if candidate < now:
                continue
            cand_utc = candidate.astimezone(timezone.utc).replace(
                second=0, microsecond=0)
            if cand_utc in taken:
                continue
            return candidate
        day += timedelta(days=1)


def load_log(path) -> list:
    """Load the published log at `path` -> list of entries ([] if missing)."""
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
    except FileNotFoundError:
        return []
    if not isinstance(data, list):
        raise ValueError("published log must be a JSON list: %s" % path)
    return data


def record_published(path, entry) -> None:
    """Append `entry` to the published log at `path` (creates file if needed)."""
    entries = load_log(path)
    entries.append(entry)
    parent = os.path.dirname(os.path.abspath(str(path)))
    if parent:
        os.makedirs(parent, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(entries, f, indent=2)
        f.write("\n")
