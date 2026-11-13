import json
import os
import sys
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

# Fixed IST offset so every expectation below is machine-independent:
# 19:30 IST == 14:00 UTC, 22:30 IST == 17:00 UTC (plan's slot rationale).
IST = timezone(timedelta(hours=5, minutes=30))
UTC = timezone.utc

SLOTS_CFG = {
    "slots": ["19:30", "22:30"],
    "warmup_posts_per_day": 1,
    "full_posts_per_day": 2,
    "warmup_until": "2026-11-28",
}


def _ist(y, m, d, hh, mm):
    return datetime(y, m, d, hh, mm, tzinfo=IST)


def _entry(slot_utc, video_id="vid-1"):
    # Same shape scheduler.py writes per the plan (Task D).
    return {"video_id": video_id, "slot_utc": slot_utc,
            "project": "p", "privacy": "unlisted"}


def test_posting_slots_config_on_disk():
    from pipeline import slots  # noqa: F401
    root = os.path.join(os.path.dirname(__file__), "..")
    with open(os.path.join(root, "queue", "posting_slots.json"),
              encoding="utf-8") as f:
        cfg = json.load(f)
    assert cfg["slots"] == ["19:30", "22:30"]
    assert cfg["warmup_posts_per_day"] == 1
    assert cfg["full_posts_per_day"] == 2
    assert cfg["warmup_until"] == "2026-11-28"


def test_warmup_returns_only_first_slot():
    from pipeline import slots
    # 20:00 IST during warm-up: today's 19:30 has passed and today's 22:30
    # must NOT be offered in warm-up mode -> next day's first slot only.
    now = _ist(2026, 11, 20, 20, 0)
    assert slots.next_slot(now, SLOTS_CFG, []) == _ist(2026, 11, 21, 19, 30)


def test_after_warmup_until_both_slots_usable():
    from pipeline import slots
    # Warm-up covers 2026-11-28 inclusive -> 2026-11-29 runs the full schedule.
    now = _ist(2026, 11, 29, 10, 0)
    assert slots.next_slot(now, SLOTS_CFG, []) == _ist(2026, 11, 29, 19, 30)
    # Past the first slot, the second slot of the same day is offered.
    now = _ist(2026, 11, 29, 20, 0)
    assert slots.next_slot(now, SLOTS_CFG, []) == _ist(2026, 11, 29, 22, 30)


def test_taken_slots_skipped():
    from pipeline import slots
    now = _ist(2026, 11, 29, 10, 0)
    # "Z" suffix must be tolerated; 14:00Z == today's 19:30 IST.
    log = [_entry("2026-11-29T14:00:00Z")]
    assert slots.next_slot(now, SLOTS_CFG, log) == _ist(2026, 11, 29, 22, 30)
    log.append(_entry("2026-11-29T17:00:00+00:00"))  # 22:30 IST used too
    assert slots.next_slot(now, SLOTS_CFG, log) == _ist(2026, 11, 30, 19, 30)


def test_same_day_cap_full_two_per_day():
    from pipeline import slots
    # Full mode: both of today's slots already recorded (2/day cap) ->
    # nothing more today; roll to tomorrow's first slot.
    now = _ist(2026, 11, 30, 18, 0)
    log = [_entry("2026-11-30T14:00:00+00:00"),
           _entry("2026-11-30T17:00:00+00:00")]
    assert slots.next_slot(now, SLOTS_CFG, log) == _ist(2026, 12, 1, 19, 30)


def test_same_day_cap_warmup_one_per_day():
    from pipeline import slots
    # Warm-up mode: today's only slot already recorded (1/day cap) ->
    # tomorrow, even though wall-clock slots remain.
    now = _ist(2026, 11, 20, 20, 0)
    log = [_entry("2026-11-20T14:00:00Z")]  # today's 19:30 IST
    assert slots.next_slot(now, SLOTS_CFG, log) == _ist(2026, 11, 21, 19, 30)


def test_rollover_to_next_day():
    from pipeline import slots
    # After the last slot of the day -> tomorrow's first allowed slot.
    now = _ist(2026, 11, 29, 22, 45)
    assert slots.next_slot(now, SLOTS_CFG, []) == _ist(2026, 11, 30, 19, 30)
    # Rollover from the last warm-up day lands on the full schedule.
    now = _ist(2026, 11, 28, 22, 45)
    assert slots.next_slot(now, SLOTS_CFG, []) == _ist(2026, 11, 29, 19, 30)


def test_warmup_until_date_is_inclusive():
    from pipeline import slots
    # 2026-11-28 itself is still warm-up (inclusive date comparison),
    # so 22:30 that evening is refused; full schedule starts the next day.
    now = _ist(2026, 11, 28, 20, 0)
    assert slots.next_slot(now, SLOTS_CFG, []) == _ist(2026, 11, 29, 19, 30)


def test_load_and_record_published_log(tmp_path):
    from pipeline import slots
    log_path = str(tmp_path / "published_log.json")
    assert slots.load_log(log_path) == []  # missing file -> empty list
    slots.record_published(log_path, _entry("2026-11-29T14:00:00Z"))
    slots.record_published(log_path, _entry("2026-11-29T17:00:00Z",
                                            video_id="vid-2"))
    data = slots.load_log(log_path)
    assert [e["video_id"] for e in data] == ["vid-1", "vid-2"]
    assert data[0]["slot_utc"] == "2026-11-29T14:00:00Z"
