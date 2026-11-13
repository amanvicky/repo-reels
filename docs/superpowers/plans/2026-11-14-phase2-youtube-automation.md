# Phase 2 — YouTube Automation Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Gated videos upload themselves to YouTube at optimal slots via the official Data API — first delivery is an **unlisted** dry-run Short, no manual steps after one-time OAuth.

**Architecture:** Three new modules — `queue.py` (slot engine with warm-up pacing, pure functions), `publish_youtube.py` (OAuth + resumable upload + `publishAt` scheduling, the only module touching Google APIs), `scheduler.py` (one tick = pick due slot → verify gate → upload → log). A Windows Task Scheduler job runs the tick every 15 minutes.

**Tech Stack:** google-api-python-client, google-auth-oauthlib (installed-app flow), existing pipeline modules. FFmpeg/Playwright not needed in Phase 2 tests.

**Spec:** `docs/superpowers/specs/2026-11-14-repo-reels-pipeline-design.md` (§7 Distribution, §8 warm-up, §10 error handling)

## Global Constraints

- **Official API only** — no unofficial login automation (spec: ban risk excluded permanently)
- Upload quota: 10,000 units/day default; upload = 1600 units → max ~6 uploads/day; scheduler must never exceed 2/day (warm-up pacing is tighter than quota — quota is the backstop)
- First live upload is **unlisted** (spec §11 dry-run rule); flipping to public is a config change the user makes explicitly
- Tokens live in `secrets/` (gitignored); no token material in code or logs
- `publish_youtube.py` is the ONLY module importing google libs (swap-ready rule)
- All timestamps local PC time for slots; `publishAt` converted to UTC RFC3339
- Offline rule: unit tests mock the API client; the live upload is the deliverable step

## File Structure

```
pipeline/queue.py            # slot engine (pure): next_slot(), warm-up logic
pipeline/publish_youtube.py  # auth(), build_metadata(), upload()
pipeline/scheduler.py        # tick(): due slot → gated video → upload → log
setup/setup_windows_task.py  # registers the Task Scheduler job (schtasks)
queue/                       # queue.json, posting_slots.json, published_log.json
secrets/                     # youtube_client_secret.json, youtube_token.json (gitignored)
style/STRATEGY.md            # growth operating manual (spec §9)
tests/test_queue.py, test_publish_meta.py, test_scheduler.py
```

Config additions (`brand/config.json`): `"channel_id": "UCJcIAm6k5itD7Rktrc9Y_nQ"`, `"yt_privacy_mode": "unlisted"`.

`queue/posting_slots.json`:
```json
{"slots": ["19:30", "22:30"], "warmup_posts_per_day": 1, "full_posts_per_day": 2, "warmup_until": "2026-11-28"}
```
(Slots are local IST: 19:30 = India evening + US morning; 22:30 = US lunch. Week 1–2 posts once daily at slots[0]; week 3+ both.)

`timeline.json` contract consumed by publish: `output/post.md` (YT_TITLE / YT_DESCRIPTION blocks), `output/final.mp4`, `audio/timeline.json` (duration check).

---

### Task A: STRATEGY.md — growth operating manual

**Files:** Create `style/STRATEGY.md`

- [ ] Write the manual covering spec §9: hook-in-1.5s rule; 30–45s length for completion; save-bait CTAs; native uploads per platform (never cross-post watermarks); first-hour comment replies (manual habit); weekly metrics review (3-sec hook rate, completion, saves, shares) with a double-down decision rule; warm-up pacing table (wk1–2: 1/day, wk3+: 2/day); posting slot rationale (IST 19:30 / 22:30 for global dev audience)
- [ ] Commit: `git commit -m "docs: growth strategy manual"`

### Task B: queue.py — slot engine (pure, offline)

**Files:** Create `pipeline/queue.py`; Test `tests/test_queue.py`

**Interfaces:** Produces `next_slot(now: datetime, slots_cfg: dict, log: list[dict]) -> datetime` — first free datetime ≥ now on a configured slot, honoring warm-up (before `warmup_until`: only slots[0], 1/day; after: all slots, 2/day); a slot is taken if `log` has an entry with `slot_utc` equal to it (compare floor-to-minute UTC). `load_log(path) -> list`, `record_published(path, entry)` appends.

- [ ] Write failing tests: warm-up returns only first slot; after warmup_until both slots used; taken slots skipped; same-day cap enforced; next day rolls over
- [ ] Verify fail → implement → verify pass
- [ ] Commit: `git commit -m "feat(phase2): slot engine with warm-up pacing"`

### Task C: publish_youtube.py — OAuth + upload (mocked tests)

**Files:** Create `pipeline/publish_youtube.py`; Test `tests/test_publish_meta.py`; Modify `requirements.txt` (+google-api-python-client, +google-auth-oauthlib)

**Interfaces:**
- `parse_post_md(path) -> {"title": str, "description": str}` (splits on `YT_TITLE:` and `YT_DESCRIPTION:`/`IG_CAPTION:` markers)
- `build_upload_body(meta: dict, tags: list[str], publish_at: datetime|None, privacy: str) -> dict` — snippet{title(≤100), description, tags, categoryId "28"}, status{privacyStatus, publishAt RFC-3339 UTC when given (must pair with privacyStatus "private"), selfDeclaredMadeForKids False}; appends `#Shorts` to tags
- `auth(client_secrets: str, token_path: str) -> Resource` — installed-app flow, `run_local_server(open_browser=True)`, cached creds auto-refreshed and rewritten to token_path
- `upload(video_path, body, creds) -> video_id` — resumable MediaFileUpload chunked, category 28 (Science & Tech); HttpError with `quotaExceeded`/`uploadLimitExceeded` re-raised as `QuotaError(RuntimeError)`

- [ ] Write failing tests: parse_post_md on the real astryx post.md fixture; build_upload_body title truncation at 100; publishAt UTC conversion ("2026-11-15 19:30+05:30" → "2026-11-15T14:00:00Z") + privacy pairing; quota error mapping (fake HttpError) — all with the google client mocked (`unittest.mock`)
- [ ] Verify fail → implement → verify pass
- [ ] Commit: `git commit -m "feat(phase2): youtube oauth + resumable upload (official API)"`

### Task D: scheduler.py — one tick, then the Windows job

**Files:** Create `pipeline/scheduler.py`, `setup/setup_windows_task.py`; Test `tests/test_scheduler.py`

**Interfaces:**
- `tick(now, config, queue_dir, project_hint=None, force_privacy=None) -> dict` decision record: {action: "wait"|"upload"|"render_upload", slot, detail}. Logic: next_slot due within now→now+15min window AND a gated video exists (`projects/<x>/output/GATE_PASS`) → upload with post.md metadata; privacy = force_privacy or config `yt_privacy_mode`; write published_log entry {video_id, slot_utc, project, privacy}; else action=wait. A project Hint lets a specific project jump the queue (spec §8).
- CLI: `python pipeline/scheduler.py --tick [--project projects/x] [--privacy unlisted]`
- `setup_windows_task.py`: `schtasks /Create /TN "GitGhost Scheduler" /SC MINUTE /MO 15 /TR "<abs python> <abs pipeline\\scheduler.py> --tick" /F` using `sys.executable`; prints the query to verify
- [ ] Write failing tests: due-slot upload decision; wait when no gated video; wait when slot not due; log entry written (mock publish.upload + auth)
- [ ] Verify fail → implement → verify pass → full suite green
- [ ] Commit: `git commit -m "feat(phase2): scheduler tick + windows task registration"`

### Task E: Live deliverable (user-assisted, not a subagent)

1. User creates Google Cloud project → enables YouTube Data API v3 → OAuth client (Desktop app) → downloads `client_secret.json` → saves as `secrets/youtube_client_secret.json` (guided walkthrough)
2. Run `python pipeline/publish_youtube.py --auth` → browser consent → token cached in `secrets/youtube_token.json`
3. Run `python pipeline/scheduler.py --tick --project projects/astryx --privacy unlisted` → astryx Short uploads **unlisted** → verify visible in Studio → report link
4. Register Task Scheduler job; commit any fixes: `git commit -m "feat(phase2): live unlisted dry-run upload"`

---

## Execution Notes

- Subagent batch: Tasks B, C, D in parallel (independent modules; no git commits from subagents — reviewer commits after review)
- Task A written by the reviewer inline (content craft)
- Live steps (Task E) need the user's GCP credentials — coordinate via chat
