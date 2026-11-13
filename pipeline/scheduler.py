"""Scheduler — one tick = due slot -> gated video -> YouTube upload -> log.

Phase 2, Task D. The Windows Task Scheduler job (setup/setup_windows_task.py)
runs `python pipeline/scheduler.py --tick` every 15 minutes. Each tick:

1. asks the slot engine (queue.next_slot) for the next free posting slot
   (warm-up pacing, taken slots and the 2/day cap live in queue.py);
2. decides: slot due within now -> now+15min AND a gated video ready
   (projects/<x>/output/GATE_PASS + output/post.md) -> upload; else wait;
3. uploads via publish_youtube (the only module touching Google APIs) with
   publishAt = the due slot converted to UTC, privacy = force_privacy or
   config["yt_privacy_mode"];
4. appends {video_id, slot_utc, project, privacy} to queue/published_log.json.

Offline rule: unit tests mock pipeline.queue and pipeline.publish_youtube;
the live upload is the deliverable step (plan Task E).
"""
import argparse
import json
import os
import sys
from datetime import datetime, timedelta, timezone

_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

if __name__ == "__main__":
    # Script mode puts pipeline/ at sys.path[0]; pipeline/queue.py would then
    # shadow the stdlib `queue` module for transitive imports (google libs ->
    # urllib3), so drop it and use the repo root instead.
    try:
        sys.path.remove(os.path.dirname(os.path.abspath(__file__)))
    except ValueError:
        pass
sys.path.insert(0, _REPO_ROOT)

from pipeline import publish_youtube, queue  # swap-ready rule (spec §15)

DUE_WINDOW = timedelta(minutes=15)      # a slot must start within this window to fire
LOG_FILENAME = "published_log.json"
SLOTS_FILENAME = "posting_slots.json"

# queue/posting_slots.json fallback (content defined in the Phase 2 plan) for
# the very first runs before the file is created.
DEFAULT_SLOTS_CFG = {
    "slots": ["19:30", "22:30"],
    "warmup_posts_per_day": 1,
    "full_posts_per_day": 2,
    "warmup_until": "2026-11-28",
}

SECRETS_DIR = os.path.join(_REPO_ROOT, "secrets")   # gitignored; token material never in code/logs
CLIENT_SECRETS = os.path.join(SECRETS_DIR, "youtube_client_secret.json")
TOKEN_PATH = os.path.join(SECRETS_DIR, "youtube_token.json")


def _aware_utc(dt):
    """Attach system-local tz to naive datetimes, convert everything to UTC."""
    if dt.tzinfo is None:
        dt = dt.astimezone()
    return dt.astimezone(timezone.utc)


def _slots_cfg(queue_dir):
    path = os.path.join(queue_dir, SLOTS_FILENAME)
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    return dict(DEFAULT_SLOTS_CFG)


def _projects_root(queue_dir):
    """Repo layout: <repo>/queue and <repo>/projects are siblings."""
    return os.path.join(os.path.dirname(os.path.abspath(queue_dir)), "projects")


def find_gated_projects(projects_root):
    """Project dirs with output/GATE_PASS + output/post.md, in scan (name) order."""
    found = []
    if not os.path.isdir(projects_root):
        return found
    for name in sorted(os.listdir(projects_root)):
        pdir = os.path.join(projects_root, name)
        out = os.path.join(pdir, "output")
        if os.path.isdir(pdir) and os.path.isfile(os.path.join(out, "GATE_PASS")) \
                and os.path.isfile(os.path.join(out, "post.md")):
            found.append(pdir)
    return found


def _is_gated(project_dir):
    out = os.path.join(project_dir, "output")
    return os.path.isfile(os.path.join(out, "GATE_PASS")) and \
        os.path.isfile(os.path.join(out, "post.md"))


def _rel_project(project_dir, projects_root):
    """Stable log identity: 'projects/<name>' (basename across drives)."""
    try:
        return os.path.relpath(project_dir,
                               os.path.dirname(projects_root)).replace(os.sep, "/")
    except ValueError:
        return os.path.basename(project_dir)


def _publish(project_dir, slot, privacy, projects_root):
    """OAuth -> build body (publishAt = slot in UTC) -> resumable upload -> log entry."""
    meta = publish_youtube.parse_post_md(os.path.join(project_dir, "output", "post.md"))
    body = publish_youtube.build_upload_body(meta, meta.get("tags", []),
                                             publish_at=_aware_utc(slot),
                                             privacy=privacy)
    creds = publish_youtube.auth(CLIENT_SECRETS, TOKEN_PATH)
    video_path = os.path.join(project_dir, "output", "final.mp4")
    video_id = publish_youtube.upload(video_path, body, creds)
    entry = {
        "video_id": video_id,
        "slot_utc": _aware_utc(slot).isoformat(),
        "project": _rel_project(project_dir, projects_root),
        "privacy": privacy,
    }
    return video_id, entry


def tick(now, config, queue_dir, project_hint=None, force_privacy=None):
    """One scheduling tick -> decision record {action: "wait"|"upload", slot, detail}.

    now: datetime (local PC time; naive or aware both accepted — made testable by
    being a parameter, the CLI passes datetime.now()).
    project_hint: a specific project jumps the queue (spec §8) — the user
    explicitly directed this publish, so the due-window check is bypassed.
    force_privacy: override config["yt_privacy_mode"] for this tick.
    """
    queue_dir = os.path.abspath(queue_dir)
    slots_cfg = _slots_cfg(queue_dir)
    log = queue.load_log(os.path.join(queue_dir, LOG_FILENAME))
    slot = queue.next_slot(now, slots_cfg, log)
    slot_utc = _aware_utc(slot)
    privacy = force_privacy or config.get("yt_privacy_mode", "unlisted")
    projects_root = _projects_root(queue_dir)

    project = None
    detail = ""
    if project_hint:
        hint = os.path.abspath(project_hint)
        if _is_gated(hint):
            project = hint                     # jump the queue (spec §8)
        else:
            detail = ("hinted project %s is not gated "
                      "(missing output/GATE_PASS or output/post.md)" % project_hint)
    elif timedelta(0) <= slot_utc - _aware_utc(now) <= DUE_WINDOW:
        gated = find_gated_projects(projects_root)
        if gated:
            project = gated[0]
        else:
            detail = ("slot due at %s but no gated project "
                      "(missing projects/<x>/output/GATE_PASS or output/post.md)"
                      % slot_utc.isoformat())
    else:
        detail = ("next slot %s is not within the %d-minute due window"
                  % (slot_utc.isoformat(), DUE_WINDOW // timedelta(minutes=1)))

    if project is None:
        return {"action": "wait", "slot": slot_utc.isoformat(), "detail": detail}

    try:
        video_id, entry = _publish(project, slot, privacy, projects_root)
    except Exception as exc:  # spec §10: publish failure never crashes the queue
        return {"action": "wait", "slot": slot_utc.isoformat(),
                "detail": "upload failed, slot released to next tick: %s" % exc}
    queue.record_published(os.path.join(queue_dir, LOG_FILENAME), entry)
    return {"action": "upload", "slot": slot_utc.isoformat(),
            "detail": "uploaded %s as %s (privacy %s)"
                      % (entry["project"], video_id, privacy)}


def main(argv=None):
    repo_root = _REPO_ROOT
    ap = argparse.ArgumentParser(description="GitGhost scheduler: one tick per run")
    ap.add_argument("--tick", action="store_true",
                    help="run one scheduling tick (pick due slot -> verify gate -> upload -> log)")
    ap.add_argument("--project", default=None,
                    help="project dir (e.g. projects/astryx) — jump the queue (spec §8)")
    ap.add_argument("--privacy", default=None,
                    help="override privacy mode for this tick (e.g. unlisted)")
    args = ap.parse_args(argv)
    if not args.tick:
        ap.error("--tick is required: "
                 "python pipeline/scheduler.py --tick [--project projects/x] [--privacy unlisted]")

    with open(os.path.join(repo_root, "brand", "config.json"), encoding="utf-8") as f:
        config = json.load(f)
    decision = tick(datetime.now(), config, os.path.join(repo_root, "queue"),
                    project_hint=args.project, force_privacy=args.privacy)
    print(json.dumps(decision, indent=2))


if __name__ == "__main__":
    main()
