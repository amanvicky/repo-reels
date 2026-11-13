"""Scheduler tick tests (Phase 2, Task D).

pipeline.queue and pipeline.publish_youtube are MOCKED (unittest.mock) —
offline rule: unit tests never touch Google APIs or the real slot engine.
`now` is injected into tick() so the tests are deterministic on any machine/TZ.
"""
import importlib
import json
import os
import sys
from datetime import datetime, timedelta, timezone
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pipeline
import pytest

IST = timezone(timedelta(hours=5, minutes=30))
UTC = timezone.utc


def _make_queue(tmp_path):
    queue_dir = tmp_path / "queue"
    queue_dir.mkdir()
    (queue_dir / "posting_slots.json").write_text(json.dumps({
        "slots": ["19:30", "22:30"],
        "warmup_posts_per_day": 1,
        "full_posts_per_day": 2,
        "warmup_until": "2026-11-28",
    }))
    return str(queue_dir)


def _make_gated_project(tmp_path, name="demoreel"):
    """Fixture project dir with output/GATE_PASS + output/post.md (gated, ready)."""
    project = tmp_path / "projects" / name
    (project / "output").mkdir(parents=True)
    (project / "output" / "GATE_PASS").write_text("ok 41.0s -18.5dB\n")
    (project / "output" / "post.md").write_text(
        "YT_TITLE: demoreel — 26.5k stars\n\nYT_DESCRIPTION:\nA ghostly find.\n")
    return project


@pytest.fixture()
def sched():
    """Import pipeline.scheduler with pipeline.queue / pipeline.publish_youtube mocked.

    Mocks are installed at BOTH levels so the real modules are never loaded,
    whether or not the parallel tasks have created them yet:
      - attributes on the `pipeline` package object (what `from pipeline import x` reads)
      - sys.modules entries (import-machinery fallback)
    """
    queue_mock = mock.MagicMock(name="pipeline.queue")
    pub_mock = mock.MagicMock(name="pipeline.publish_youtube")
    queue_mock.load_log.return_value = []
    pub_mock.parse_post_md.return_value = {"title": "demoreel — 26.5k stars",
                                           "description": "A ghostly find."}
    pub_mock.upload.return_value = "vid123"  # publish.upload returns video_id

    saved = sys.modules.pop("pipeline.scheduler", None)
    try:
        with mock.patch.object(pipeline, "queue", queue_mock, create=True), \
             mock.patch.object(pipeline, "publish_youtube", pub_mock, create=True), \
             mock.patch.dict(sys.modules, {"pipeline.queue": queue_mock,
                                           "pipeline.publish_youtube": pub_mock}):
            mod = importlib.import_module("pipeline.scheduler")
        yield mod, queue_mock, pub_mock
    finally:
        sys.modules.pop("pipeline.scheduler", None)
        if saved is not None:
            sys.modules["pipeline.scheduler"] = saved


def test_due_slot_with_gated_project_uploads(sched, tmp_path):
    """Slot due within the 15-min window AND a gated project exists -> action "upload"."""
    scheduler, queue_mock, pub_mock = sched
    queue_dir = _make_queue(tmp_path)
    project = _make_gated_project(tmp_path)
    now = datetime(2026, 11, 15, 19, 20, tzinfo=IST)          # local PC time
    slot = datetime(2026, 11, 15, 19, 30, tzinfo=IST)         # 10 min ahead -> due
    queue_mock.next_slot.return_value = slot
    config = {"yt_privacy_mode": "unlisted"}

    decision = scheduler.tick(now, config, queue_dir)

    assert decision["action"] == "upload"
    assert decision["slot"] == "2026-11-15T14:00:00+00:00"    # due slot in UTC

    # due decision came from queue.next_slot(now, slots_cfg, log)
    queue_mock.load_log.assert_called_once_with(
        os.path.abspath(os.path.join(queue_dir, "published_log.json")))
    queue_mock.next_slot.assert_called_once_with(now, mock.ANY, [])
    assert queue_mock.next_slot.call_args[0][1]["slots"] == ["19:30", "22:30"]

    # upload body built from post.md metadata; publishAt = due slot in UTC;
    # privacy = config["yt_privacy_mode"]
    pub_mock.parse_post_md.assert_called_once_with(
        os.path.join(str(project), "output", "post.md"))
    pub_mock.build_upload_body.assert_called_once()
    b_args, b_kwargs = pub_mock.build_upload_body.call_args
    assert b_args[0] is pub_mock.parse_post_md.return_value
    assert b_args[1] == []
    assert b_kwargs["publish_at"] == datetime(2026, 11, 15, 14, 0, tzinfo=UTC)
    assert b_kwargs["privacy"] == "unlisted"

    # auth called (mocked), upload called with final.mp4 + built body + creds
    pub_mock.auth.assert_called_once()
    assert os.path.basename(pub_mock.auth.call_args[0][0]) == "youtube_client_secret.json"
    pub_mock.upload.assert_called_once()
    u_args = pub_mock.upload.call_args[0]
    assert u_args[0] == os.path.join(str(project), "output", "final.mp4")
    assert u_args[1] is pub_mock.build_upload_body.return_value
    assert u_args[2] is pub_mock.auth.return_value
    assert "vid123" in decision["detail"]


def test_wait_when_no_gated_video(sched, tmp_path):
    """Slot due but no projects/<x>/output/GATE_PASS anywhere -> action "wait"."""
    scheduler, queue_mock, pub_mock = sched
    queue_dir = _make_queue(tmp_path)          # no projects/ dir at all
    now = datetime(2026, 11, 15, 19, 20, tzinfo=IST)
    queue_mock.next_slot.return_value = datetime(2026, 11, 15, 19, 30, tzinfo=IST)

    decision = scheduler.tick(now, {"yt_privacy_mode": "unlisted"}, queue_dir)

    assert decision["action"] == "wait"
    assert "no gated project" in decision["detail"]
    pub_mock.build_upload_body.assert_not_called()
    pub_mock.upload.assert_not_called()
    queue_mock.record_published.assert_not_called()


def test_wait_when_slot_not_due(sched, tmp_path):
    """Gated project exists but next slot is hours away -> action "wait"."""
    scheduler, queue_mock, pub_mock = sched
    queue_dir = _make_queue(tmp_path)
    _make_gated_project(tmp_path)
    now = datetime(2026, 11, 15, 10, 0, tzinfo=IST)
    queue_mock.next_slot.return_value = datetime(2026, 11, 15, 19, 30, tzinfo=IST)

    decision = scheduler.tick(now, {"yt_privacy_mode": "unlisted"}, queue_dir)

    assert decision["action"] == "wait"
    assert "not" in decision["detail"]         # reason names the due window
    pub_mock.parse_post_md.assert_not_called()
    pub_mock.build_upload_body.assert_not_called()
    pub_mock.upload.assert_not_called()
    queue_mock.record_published.assert_not_called()


def test_published_log_entry_written(sched, tmp_path):
    """Successful tick appends {video_id, slot_utc, project, privacy} via record_published."""
    scheduler, queue_mock, pub_mock = sched
    queue_dir = _make_queue(tmp_path)
    _make_gated_project(tmp_path)
    now = datetime(2026, 11, 15, 19, 20, tzinfo=IST)
    queue_mock.next_slot.return_value = datetime(2026, 11, 15, 19, 30, tzinfo=IST)

    decision = scheduler.tick(now, {"yt_privacy_mode": "unlisted"}, queue_dir)

    assert decision["action"] == "upload"
    queue_mock.record_published.assert_called_once()
    log_path, entry = queue_mock.record_published.call_args[0]
    assert log_path == os.path.abspath(os.path.join(queue_dir, "published_log.json"))
    assert set(entry.keys()) == {"video_id", "slot_utc", "project", "privacy"}
    assert entry["video_id"] == "vid123"                    # publish.upload return value
    assert entry["slot_utc"] == "2026-11-15T14:00:00+00:00"
    assert entry["project"] == "projects/demoreel"
    assert entry["privacy"] == "unlisted"
