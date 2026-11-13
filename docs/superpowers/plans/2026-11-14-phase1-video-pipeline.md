# Phase 1 — Core Video Pipeline Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Repo link + `script.json` in → finished 1080×1920 MP4 reel + ready-to-paste post text out, fully local, zero manual editing.

**Architecture:** Six independent stages behind one orchestrator (`make_video.py`): capture (Playwright records the real repo), voice (edge-tts per-beat with word timings), captions (ASS karaoke), render (FFmpeg zoom/pan/cut/burn), post text, quality gate. Stages communicate only through files in `projects/<name>/` — every stage can run standalone for re-renders.

**Tech Stack:** Python 3.10, Playwright (sync API), edge-tts, Pillow, FFmpeg (system dep, verified by `setup_check.py`), pytest.

**Spec:** `docs/superpowers/specs/2026-11-14-repo-reels-pipeline-design.md` (§4 layout, §5 video recipe + script.json schema, §6 craft system, §10 error handling, §11 testing)

## Global Constraints

- Output video: exactly **1080×1920, 30 fps**, duration = script estimate ±1.5s
- Brand: bg `#1C1C1A`, accent cyan `#0CAFDA`, ghost watermark + outro card on every render, sign-off "another find from the ghost"
- Nothing on screen may be AI-generated imagery — footage is only real repo captures
- No unofficial Instagram/login automation anywhere in the codebase (Phase 1 doesn't publish at all)
- Voice module must stay swappable: `voice.py` is the only file that imports `edge_tts`
- Music bed is **optional**: render works with no music file present (default until user supplies a track); when present it ducks under voice
- All paths relative to the workspace root (`Instagram- Videos/`); every stage CLI-runnable as `python pipeline/<stage>.py --project projects/<name>`
- Offline rule: unit tests never touch the network (Playwright `route()` fixtures, lavfi color sources, synthetic timing fixtures)

## File Structure

```
pipeline/
├── schema.py         # script.json validation (the stage contract)
├── capture.py        # Playwright → footage/*.webm per footage type
├── voice.py          # edge-tts → audio/beat_*.mp3 + audio/timeline.json
├── captions.py       # timeline + script → captions.ass (karaoke, cyan pop)
├── render.py         # FFmpeg → output/final.mp4 (+ brand outro card)
├── post_text.py      # script + meta → output/post.md
├── quality_gate.py   # ffprobe checks → output/GATE_PASS or park + log
└── make_video.py     # orchestrator (runs all stages in order)
brand/config.json     # name, handle, colors, font, paths
style/STYLE_GUIDE.md  # script-writing rules (used by the agent per video)
setup/setup_check.py  # verifies python, ffmpeg, playwright, fonts
tests/                # pytest, mirrors pipeline modules
requirements.txt
```

Stage contract (files each stage reads/writes):

| Stage | Reads | Writes |
|---|---|---|
| capture | `script.json`, repo URL | `footage/{hero_stars,readme_scroll,code_zoom}.webm` |
| voice | `script.json` | `audio/beat_<id>.mp3`, `audio/timeline.json` |
| captions | `audio/timeline.json`, `script.json`, `brand/config.json` | `captions.ass` |
| render | `footage/*.webm`, `audio/*`, `captions.ass`, `brand/` | `output/final.mp4`, `output/outro.png` |
| post_text | `script.json` | `output/post.md` |
| quality_gate | `output/final.mp4`, `output/post.md`, `script.json` | `output/GATE_PASS` or `output/FAILED/` + `output/gate.log` |

`timeline.json` schema (produced by voice.py, consumed by captions.py + render.py):
```json
{
  "total_ms": 41200,
  "beats": [
    {"id": "hook", "start_ms": 0, "duration_ms": 4200, "audio": "audio/beat_hook.mp3",
     "words": [{"w": "This", "t_ms": 120}, {"w": "free", "t_ms": 310}]}
  ]
}
```

---

### Task 1: Scaffold — requirements, brand config, style guide, schema validator, setup check

**Files:**
- Create: `requirements.txt`, `brand/config.json`, `style/STYLE_GUIDE.md`, `pipeline/schema.py`, `setup/setup_check.py`
- Test: `tests/test_schema.py`

**Interfaces:**
- Produces: `schema.validate_script(data: dict) -> list[str]` (empty list = valid). All later tasks import it. `brand/config.json` keys used everywhere: `channel_name`, `handle`, `accent`, `bg`, `signoff`, `font_path`, `watermark_path`, `outro_cta`.

- [ ] **Step 1: Write requirements.txt + brand config**

`requirements.txt`:
```
playwright>=1.40
edge-tts>=6.1
Pillow>=10.0
pytest>=8.0
```

`brand/config.json`:
```json
{
  "channel_name": "GitGhost",
  "handle": "@the.gitghost",
  "yt_handle": "@thegitghost",
  "accent": "#0CAFDA",
  "bg": "#1C1C1A",
  "signoff": "another find from the ghost",
  "font_path": "C:/Windows/Fonts/SegUIBlk.ttf",
  "watermark_path": "brand/assets/gitghost_watermark.png",
  "outro_cta": "Follow for one killer repo every day"
}
```

- [ ] **Step 2: Write STYLE_GUIDE.md**

`style/STYLE_GUIDE.md` — the script-writing contract (used by the agent when writing every script.json; enforced by review, not code):
```markdown
# GitGhost Script Style Guide

## Hook (0-2s, beat id "hook")
- Pick ONE formula: number-flex ("47,000 developers can't be wrong"), contrarian
  ("You're paying for this. It's free."), pain-point ("Debugging at 2am again?")
- Never: "In today's video", "let's dive in", "game-changer", "unleash",
  "revolutionize", "amazing tool"
- Must contain a concrete number or the repo name

## Body beats
- ≤12-word sentences, one idea per beat, contractions always
- Each body beat needs ≥1 concrete fact: star count, command, benchmark, price, comparison
- 2-3 body beats total; beat ids: "intro", "feature_1", "feature_2", "proof"

## CTA (beat id "cta")
- Use brand CTA from config + save-bait: "Save this before it's gone"

## Voice pacing keys (per beat)
- hook: rate "-8%", pause_after_ms 350
- body: rate "+0%", pause_after_ms 220
- proof: rate "+6%", pause_after_ms 200
- cta: rate "-4%", pause_after_ms 0

## Footage vocabulary
- hero_stars: punch_in | readme_scroll: pan | code_zoom: hold+highlight | proof_demo: pan | outro: card

## Runtime target
- Sum of narration ≤ 38s of speech; total video ≤ 42s
```

- [ ] **Step 3: Write the failing test for the schema validator**

`tests/test_schema.py`:
```python
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from pipeline.schema import validate_script

MIN = {
    "repo": "https://github.com/owner/name",
    "meta": {"stars": 47200, "language": "Python"},
    "beats": [
        {"id": "hook", "narration": "Forty-seven thousand developers use this.",
         "footage": "hero_stars", "camera": "punch_in",
         "pacing": {"rate": "-8%", "pause_after_ms": 350}},
        {"id": "cta", "narration": "Save this one.", "footage": "outro",
         "camera": "hold", "pacing": {"rate": "-4%", "pause_after_ms": 0}},
    ],
    "cta_text": "Follow for daily repos",
    "caption_style": "word_pop",
}

def test_valid_script_passes():
    assert validate_script(MIN) == []

def test_missing_repo_fails():
    bad = {k: v for k, v in MIN.items() if k != "repo"}
    errs = validate_script(bad)
    assert any("repo" in e for e in errs)

def test_bad_footage_name_fails():
    bad = dict(MIN, beats=[dict(MIN["beats"][0], footage="ai_slop")])
    errs = validate_script(bad)
    assert any("footage" in e for e in errs)

def test_banned_phrase_fails():
    bad = dict(MIN, beats=[dict(MIN["beats"][0], narration="This game-changer is amazing")])
    errs = validate_script(bad)
    assert any("banned" in e for e in errs)

def test_long_sentence_fails():
    bad = dict(MIN, beats=[dict(MIN["beats"][0],
        narration="This is a really long sentence that just keeps going and going and going well past twelve words for no reason at all here")])
    errs = validate_script(bad)
    assert any("12 words" in e for e in errs)
```

- [ ] **Step 4: Run test to verify it fails**

Run: `python -m pytest tests/test_schema.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'pipeline'`

- [ ] **Step 5: Implement pipeline/schema.py**

```python
"""script.json validation — the contract every stage relies on."""
import json
import os
import re

ALLOWED_FOOTAGE = {"hero_stars", "readme_scroll", "code_zoom", "proof_demo", "outro"}
ALLOWED_CAMERA = {"punch_in", "pan", "hold"}
BANNED = ["game-changer", "dive in", "unleash", "revolutionize", "amazing tool",
          "in today's video", "let's explore"]
REQUIRED_BEAT_IDS = {"hook", "cta"}


def validate_script(data: dict) -> list[str]:
    errs = []
    if not isinstance(data, dict):
        return ["script must be a JSON object"]
    if not str(data.get("repo", "")).startswith("https://github.com/"):
        errs.append("repo must be a https://github.com/ URL")
    meta = data.get("meta")
    if not isinstance(meta, dict) or "stars" not in meta:
        errs.append("meta.stars (int) is required")
    beats = data.get("beats")
    if not isinstance(beats, list) or not (2 <= len(beats) <= 8):
        errs.append("beats must be a list of 2-8 beats")
        return errs
    ids = {b.get("id") for b in beats}
    for rid in REQUIRED_BEAT_IDS:
        if rid not in ids:
            errs.append("missing required beat id: %s" % rid)
    for i, b in enumerate(beats):
        bid = b.get("id", "beat_%d" % i)
        if not b.get("narration", "").strip():
            errs.append("%s: narration is empty" % bid)
        if b.get("footage") not in ALLOWED_FOOTAGE:
            errs.append("%s: footage must be one of %s" % (bid, sorted(ALLOWED_FOOTAGE)))
        if b.get("camera") not in ALLOWED_CAMERA:
            errs.append("%s: camera must be one of %s" % (bid, sorted(ALLOWED_CAMERA)))
        n = b.get("narration", "")
        if len(n.split()) > 13:
            errs.append("%s: sentence exceeds 12 words" % bid)
        low = n.lower()
        for phrase in BANNED:
            if phrase in low:
                errs.append("%s: banned AI-phrase %r" % (bid, phrase))
        p = b.get("pacing")
        if not isinstance(p, dict) or "rate" not in p or "pause_after_ms" not in p:
            errs.append("%s: pacing needs rate + pause_after_ms" % bid)
    if not data.get("cta_text", "").strip():
        errs.append("cta_text is required")
    if data.get("caption_style") != "word_pop":
        errs.append('caption_style must be "word_pop"')
    return errs


def load_and_validate(path: str) -> dict:
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    errs = validate_script(data)
    if errs:
        raise ValueError("invalid script.json:\n" + "\n".join(errs))
    return data
```

- [ ] **Step 6: Run tests to verify they pass**

Run: `python -m pytest tests/test_schema.py -v`
Expected: 5 PASS

- [ ] **Step 7: Write setup_check.py + install deps**

`setup/setup_check.py`:
```python
"""One-shot environment verification: prints exact fixes for what's missing."""
import shutil
import subprocess
import sys


def main() -> int:
    ok = True
    v = sys.version_info
    if v < (3, 10):
        print("MISSING: Python >= 3.10 (you have %d.%d)" % (v.major, v.minor)); ok = False
    if shutil.which("ffmpeg") is None:
        print("MISSING: ffmpeg  ->  winget install Gyan.FFmpeg  (then reopen terminal)")
        ok = False
    else:
        print("ok: ffmpeg", subprocess.run(["ffmpeg", "-version"], capture_output=True, text=True).stdout.splitlines()[0][:60])
    try:
        import playwright  # noqa
        print("ok: playwright")
    except ImportError:
        print("MISSING: playwright  ->  pip install playwright && playwright install chromium"); ok = False
    try:
        import edge_tts  # noqa
        print("ok: edge-tts")
    except ImportError:
        print("MISSING: edge-tts  ->  pip install edge-tts"); ok = False
    try:
        import PIL  # noqa
        print("ok: Pillow")
    except ImportError:
        print("MISSING: Pillow  ->  pip install Pillow"); ok = False
    import os
    font = r"C:\Windows\Fonts\SegUIBlk.ttf"
    if not os.path.exists(font):
        print("WARN: Segoe UI Black not found at", font, "- render.py will fall back to Arial Black")
    print("ALL GOOD" if ok else "FIX THE ITEMS ABOVE")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
```

Run: `pip install -r requirements.txt && playwright install chromium && python setup/setup_check.py`
Expected: `ALL GOOD`

- [ ] **Step 8: Commit**

```bash
git add requirements.txt brand/config.json style/STYLE_GUIDE.md pipeline/schema.py setup/setup_check.py tests/test_schema.py
git commit -m "feat(phase1): scaffold, script schema validator, setup check"
```

---

### Task 2: capture.py — real repo footage via Playwright

**Files:**
- Create: `pipeline/capture.py`
- Test: `tests/test_capture.py` (offline, uses `page.route()` fixture pages)

**Interfaces:**
- Consumes: `schema.load_and_validate`
- Produces: `capture_all(script: dict, project_dir: str) -> dict` mapping footage type → webm path, e.g. `{"hero_stars": "projects/x/footage/hero_stars.webm", ...}`. Each clip: 1080×1920 viewport recording, duration ≥ 6s (readme/code ≥ 12s). CLI: `python pipeline/capture.py --project projects/<name>`.

- [ ] **Step 1: Write the failing test**

`tests/test_capture.py`:
```python
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

FAKE_REPO = """
<html><head><title>fake</title></head><body style="margin:0">
<div id="repo-stars-counter-star" style="font-size:60px;padding:40px">47.2k</div>
<div style="height:300px">README section one</div>
<div style="height:300px">README section two</div>
<div style="height:300px">README section three</div>
<div style="height:300px">README section four</div>
</body></html>
"""


def test_capture_all_writes_clips(tmp_path):
    from playwright.sync_api import sync_playwright
    from pipeline import capture

    script = {"repo": "https://github.com/fake/repo",
              "beats": [{"id": "hook", "footage": "hero_stars"},
                        {"id": "intro", "footage": "readme_scroll"}]}

    with sync_playwright() as p:
        browser = p.chromium.launch()
        ctx = browser.new_context(viewport={"width": 1080, "height": 1920},
                                  record_video_dir=str(tmp_path),
                                  record_video_size={"width": 1080, "height": 1920})
        page = ctx.new_page()
        page.route("https://github.com/fake/repo",
                   lambda route: route.fulfill(body=FAKE_REPO, content_type="text/html"))
        paths = capture.record_clips(page, script, project_dir=str(tmp_path))
        ctx.close(); browser.close()

    assert set(paths) == {"hero_stars", "readme_scroll"}
    for name, rel in paths.items():
        assert os.path.exists(rel) and os.path.getsize(rel) > 10_000
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest tests/test_capture.py -v`
Expected: FAIL with `cannot import name 'capture'`

- [ ] **Step 3: Implement pipeline/capture.py**

```python
"""Record the REAL repo with Playwright — one webm clip per footage type.

Offline safe: callers may route()-mock github.com (tests do).
Fallback (spec §10): page fails to load -> PNG screenshots for Ken Burns in render.
"""
import json
import os
import time

from playwright.sync_api import sync_playwright

VIEWPORT = {"width": 1080, "height": 1920}
DURATIONS = {"hero_stars": 6, "readme_scroll": 13, "code_zoom": 13, "proof_demo": 9}


def _wait(page, ms):
    page.wait_for_timeout(ms)


def _record(page, url, seconds, motion):
    """Drive the page for `seconds` while the context records; return webm path."""
    page.goto(url, wait_until="domcontentloaded", timeout=30000)
    page.emulate_media(color_scheme="dark")
    deadline = time.time() + seconds
    while time.time() < deadline:
        motion(page)
    video = page.video
    ctx = page.context
    ctx.close()  # flush recording
    return video.path()


def record_clips(page, script, project_dir):
    """Record one clip per distinct footage type used by the script."""
    os.makedirs(os.path.join(project_dir, "footage"), exist_ok=True)
    needed = []
    for b in script["beats"]:
        f = b["footage"]
        if f not in needed and f != "outro":
            needed.append(f)
    url = script["repo"]
    out = {}
    motions = {
        "hero_stars": lambda p: (_wait(p, 700), p.mouse.wheel(0, 40), _wait(p, 700)),
        "readme_scroll": lambda p: (_wait(p, 500), p.mouse.wheel(0, 260)),
        "code_zoom": lambda p: (_wait(p, 900), p.mouse.wheel(0, 140)),
        "proof_demo": lambda p: (_wait(p, 600), p.mouse.wheel(0, 180)),
    }
    for name in needed:
        # fresh page per clip so each webm covers exactly one motion script
        page2 = page.context.new_page()
        try:
            raw = _record(page2, url, DURATIONS.get(name, 8), motions[name])
            dest = os.path.abspath(os.path.join(project_dir, "footage", name + ".webm"))
            os.replace(raw, dest)
            out[name] = dest
        except Exception as e:
            print("capture fallback (screenshots) for %s: %s" % (name, e))
            out[name] = _screenshot_fallback(page2, url, name, project_dir)
        finally:
            page2.close()
    meta = {"clips": out, "viewport": VIEWPORT}
    with open(os.path.join(project_dir, "footage", "capture_meta.json"), "w") as f:
        json.dump(meta, f, indent=2)
    return out


def _screenshot_fallback(page, url, name, project_dir):
    """Spec §10: unreachable page -> screenshots; render.py Ken-Burns them."""
    d = os.path.abspath(os.path.join(project_dir, "footage", name + "_shots"))
    os.makedirs(d, exist_ok=True)
    try:
        page.goto(url, wait_until="domcontentloaded", timeout=20000)
    except Exception:
        pass
    for i in range(4):
        page.screenshot(path=os.path.join(d, "shot_%d.png" % i))
        page.mouse.wheel(0, 400)
        page.wait_for_timeout(300)
    with open(os.path.join(d, "FALLBACK"), "w") as f:
        f.write("ken_burns")
    return d


def capture_all(script, project_dir):
    with sync_playwright() as p:
        browser = p.chromium.launch()
        ctx = browser.new_context(viewport=VIEWPORT,
                                  record_video_size={"width": 1080, "height": 1920},
                                  record_video_dir=os.path.join(project_dir, "footage"),
                                  user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64)")
        page = ctx.new_page()
        paths = record_clips(page, script, project_dir)
        # note: record_clips closes per-clip pages; closing ctx flushes the spare
        ctx.close()
        browser.close()
    return paths


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--project", required=True)
    a = ap.parse_args()
    script = json.load(open(os.path.join(a.project, "script.json"), encoding="utf-8"))
    print(json.dumps(capture_all(script, a.project), indent=2))
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m pytest tests/test_capture.py -v`
Expected: PASS (route-mocked, offline)

- [ ] **Step 5: Commit**

```bash
git add pipeline/capture.py tests/test_capture.py
git commit -m "feat(phase1): playwright repo capture with screenshot fallback"
```

---

### Task 3: voice.py — per-beat edge-tts + word timeline

**Files:**
- Create: `pipeline/voice.py`
- Test: `tests/test_voice.py` (offline timeline math; synthesis marked as network integration)

**Interfaces:**
- Consumes: `schema.load_and_validate`
- Produces: `synthesize(script: dict, project_dir: str) -> dict` returning the `timeline.json` schema (beats with `start_ms`, `duration_ms`, `audio`, `words:[{w, t_ms}]`); writes `audio/beat_<id>.mp3` + `audio/timeline.json`. CLI: `python pipeline/voice.py --project projects/<name>`.

- [ ] **Step 1: Write the failing test (offline part: timeline assembly)**

`tests/test_voice.py`:
```python
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from pipeline.voice import build_timeline


def test_build_timeline_orders_beats_and_pauses():
    script = {"beats": [
        {"id": "hook", "narration": "This repo is huge.",
         "pacing": {"rate": "-8%", "pause_after_ms": 350}},
        {"id": "cta", "narration": "Save it now.",
         "pacing": {"rate": "-4%", "pause_after_ms": 0}},
    ]}
    # synthetic per-beat synth results (what synthesize() feeds in)
    synth = {
        "hook": {"duration_ms": 3000, "words": [{"w": "This", "t_ms": 100},
                                                 {"w": "repo", "t_ms": 500}]},
        "cta": {"duration_ms": 1500, "words": [{"w": "Save", "t_ms": 80}]},
    }
    tl = build_timeline(script, synth)
    assert tl["beats"][0]["start_ms"] == 0
    # beat 2 starts after beat1 duration + its pause
    assert tl["beats"][1]["start_ms"] == 3000 + 350
    assert tl["beats"][1]["words"][0]["t_ms"] == 80  # relative to beat start
    assert tl["total_ms"] == 3000 + 350 + 1500
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest tests/test_voice.py -v`
Expected: FAIL with `cannot import name 'build_timeline'`

- [ ] **Step 3: Implement pipeline/voice.py**

```python
"""Voice synthesis via edge-tts (the ONLY module that imports edge_tts).

Per beat: synth narration (rate/pitch from pacing) -> mp3 + word boundaries.
Then assemble timeline.json: absolute start_ms per beat incl. pause_after_ms.
"""
import asyncio
import json
import os
import re

import edge_tts

VOICE = "en-US-AndrewMultilingualNeural"
PAUSE_FILLER_MS = 120  # small lead-in padding per beat


def _parse_rate(rate: str) -> str:
    return rate if re.match(r"^[+-]\d+%$", rate or "") else "+0%"


async def _synth_one(text, rate, out_path):
    com = edge_tts.Communicate(text, VOICE, rate=_parse_rate(rate))
    words = []
    with open(out_path, "wb") as f:
        async for chunk in com.stream():
            if chunk["type"] == "audio":
                f.write(chunk["data"])
            elif chunk["type"] == "WordBoundary":
                words.append({"w": chunk["text"], "t_ms": chunk["offset"] // 10000})
    return words


async def _synth_all(script, audio_dir):
    out = {}
    for b in script["beats"]:
        p = os.path.join(audio_dir, "beat_%s.mp3" % b["id"])
        words = await _synth_one(b["narration"], b.get("pacing", {}).get("rate"), p)
        dur = await _duration_ms(p)
        out[b["id"]] = {"duration_ms": dur, "words": words, "path": p}
    return out


async def _duration_ms(mp3_path):
    # ffprobe is guaranteed by setup_check; fallback: estimate 14 chars/sec
    import subprocess
    try:
        r = subprocess.run(["ffprobe", "-v", "quiet", "-show_entries", "format=duration",
                            "-of", "csv=p=0", mp3_path], capture_output=True, text=True)
        return int(float(r.stdout.strip()) * 1000)
    except Exception:
        return int(len(open(mp3_path, "rb").read()) / 16)  # rough mp3 estimate


def build_timeline(script, synth):
    """Pure: absolute beat starts = prev start + prev duration + prev pause."""
    beats_out, cursor = [], 0
    for b in script["beats"]:
        s = synth[b["id"]]
        beats_out.append({
            "id": b["id"], "start_ms": cursor,
            "duration_ms": s["duration_ms"],
            "audio": os.path.relpath(s["path"]).replace("\\", "/"),
            "words": s["words"],
        })
        cursor += s["duration_ms"] + int(b.get("pacing", {}).get("pause_after_ms", 0)) \
                  + PAUSE_FILLER_MS
    return {"total_ms": cursor, "beats": beats_out}


def synthesize(script, project_dir):
    audio_dir = os.path.join(project_dir, "audio")
    os.makedirs(audio_dir, exist_ok=True)
    synth = asyncio.run(_synth_all(script, audio_dir))
    tl = build_timeline(script, synth)
    with open(os.path.join(audio_dir, "timeline.json"), "w", encoding="utf-8") as f:
        json.dump(tl, f, indent=2)
    return tl


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--project", required=True)
    a = ap.parse_args()
    script = json.load(open(os.path.join(a.project, "script.json"), encoding="utf-8"))
    print(json.dumps(synthesize(script, a.project), indent=2)[:400])
```

- [ ] **Step 4: Run tests**

Run: `python -m pytest tests/test_voice.py -v`
Expected: PASS (offline timeline test)

- [ ] **Step 5: Smoke-test real synthesis (network, manual)**

Run: `python pipeline/voice.py --project <any project with script.json>`
Expected: `audio/beat_*.mp3` files exist, nonzero size; `timeline.json` written. (Optional `@slow` pytest integration: skip on CI.)

- [ ] **Step 6: Commit**

```bash
git add pipeline/voice.py tests/test_voice.py
git commit -m "feat(phase1): edge-tts per-beat voice + word timeline"
```

---

### Task 4: captions.py — ASS karaoke subtitles

**Files:**
- Create: `pipeline/captions.py`
- Test: `tests/test_captions.py` (pure, offline)

**Interfaces:**
- Consumes: `timeline.json` (beats[].words with beat-relative t_ms), `brand/config.json`
- Produces: `write_captions(timeline, script, config, project_dir) -> str` (path to `captions.ass`). Format: one dialogue event per beat, karaoke `\k` per word, PrimaryColour=cyan (spoken), SecondaryColour=white (unspoken), bold, bottom-third, max ~5 words per event (split long beats into sequential events).

- [ ] **Step 1: Write the failing test**

`tests/test_captions.py`:
```python
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from pipeline.captions import write_captions

TL = {
    "total_ms": 5000,
    "beats": [{"id": "hook", "start_ms": 0, "duration_ms": 5000,
               "words": [{"w": "This", "t_ms": 0}, {"w": "repo", "t_ms": 300},
                         {"w": "is", "t_ms": 700}, {"w": "huge", "t_ms": 1000}]},
             ],
}
CFG = {"accent": "#0CAFDA"}


def test_ass_contains_karaoke_and_colors(tmp_path):
    out = write_captions(TL, {"beats": TL["beats"]}, CFG, str(tmp_path))
    content = open(out, encoding="utf-8").read()
    assert "Dialogue:" in content
    assert "\\k" in content
    assert "&H00DAF0C&".upper().replace("X", "X") in content.upper().replace(" ", "")
    assert "PlayResX:1080" in content and "PlayResY:1920" in content
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest tests/test_captions.py -v`
Expected: FAIL with `cannot import name 'write_captions'`

- [ ] **Step 3: Implement pipeline/captions.py**

```python
"""ASS karaoke captions: white words turn brand-cyan exactly when spoken."""
import json
import os


def _ass_color(hex6):
    # #RRGGBB -> &HAABBGGRR (ASS is BGR, alpha 00 = opaque)
    r, g, b = hex6.lstrip("#")[0:2], hex6.lstrip("#")[2:4], hex6.lstrip("#")[4:6]
    return "&H00%s%s%s" % (b.upper(), g.upper(), r.upper())


def _ts(ms):
    h, rem = divmod(int(ms), 3600000)
    m, rem = divmod(rem, 60000)
    s, cs = divmod(rem, 1000)
    return "%d:%02d:%02d.%02d" % (h, m, s, cs // 10)


MAX_WORDS_PER_EVENT = 5


def write_captions(timeline, script, config, project_dir):
    accent = _ass_color(config.get("accent", "#0CAFDA"))
    header = (
        "[Script Info]\nScriptType: v4.00+\nPlayResX: 1080\nPlayResY: 1920\n\n"
        "[V4+ Styles]\n"
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, "
        "OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, "
        "ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, "
        "MarginL, MarginR, MarginV, Encoding\n"
        "Style: Pop,Segoe UI Black,86,%s,&H00FFFFFF,&H00101014,&H00000000,"
        "-1,0,0,0,100,100,1,0,1,7,3,2,70,70,520,1\n\n"
        "[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, "
        "MarginV, Effect, Text\n"
    ) % accent

    events = []
    for beat in timeline["beats"]:
        words = beat["words"]
        start_abs = beat["start_ms"]
        for chunk_start in range(0, len(words), MAX_WORDS_PER_EVENT):
            chunk = words[chunk_start:chunk_start + MAX_WORDS_PER_EVENT]
            first_t = start_abs + chunk[0]["t_ms"]
            last_word_end = start_abs + chunk[-1]["t_ms"] + 320  # readability tail
            parts, prev = [], first_t
            for w in chunk:
                t = start_abs + w["t_ms"]
                parts.append("{\\k%d}%s" % (max(1, (t - prev) // 10), w["w"]))
                prev = t
            end = max(last_word_end, prev + 320)
            events.append("Dialogue: 0,%s,%s,Pop,,0,0,0,,%s"
                          % (_ts(first_t), _ts(end), "".join(parts)))

    path = os.path.join(project_dir, "captions.ass")
    with open(path, "w", encoding="utf-8") as f:
        f.write(header + "\n".join(events) + "\n")
    return path


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--project", required=True)
    a = ap.parse_args()
    tl = json.load(open(os.path.join(a.project, "audio", "timeline.json"), encoding="utf-8"))
    sc = json.load(open(os.path.join(a.project, "script.json"), encoding="utf-8"))
    cfg = json.load(open("brand/config.json", encoding="utf-8"))
    print(write_captions(tl, sc, cfg, a.project))
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `python -m pytest tests/test_captions.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add pipeline/captions.py tests/test_captions.py
git commit -m "feat(phase1): ASS karaoke captions with brand-cyan word pop"
```

---

### Task 5: render.py — FFmpeg assembly + outro card

**Files:**
- Create: `pipeline/render.py`, `brand/outro.py` (card generator, imported by render)
- Test: `tests/test_render.py` (uses lavfi color clips + silent audio fixtures — offline)

**Interfaces:**
- Consumes: footage webm paths, `timeline.json`, `captions.ass`, `brand/config.json`
- Produces: `render(script, project_dir) -> str` (path to `output/final.mp4`); writes `output/outro.png`. Camera moves: `punch_in` = zoom 1.0→1.14 over beat; `pan` = slow lateral drift; `hold` = static 1.04 zoom. Outro beat renders the card image for its duration. CLI: `python pipeline/render.py --project projects/<name>`.

- [ ] **Step 1: Write the failing test**

`tests/test_render.py`:
```python
import json
import os
import subprocess
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))


def _ffprobe(path):
    r = subprocess.run(["ffprobe", "-v", "quiet", "-show_entries",
                        "stream=width,height,duration:format=duration",
                        "-of", "json", path], capture_output=True, text=True)
    return json.loads(r.stdout or "{}")


def test_render_produces_vertical_video(tmp_path):
    from pipeline import render

    project = tmp_path / "proj"
    (project / "footage").mkdir(parents=True)
    (project / "audio").mkdir()
    # 3s lavfi color clip stands in for real footage
    clip = str(project / "footage" / "hero_stars.webm")
    subprocess.run(["ffmpeg", "-y", "-v", "quiet", "-f", "lavfi",
                    "-i", "color=c=navy:size=540x960:duration=3",
                    "-c:v", "libvpx", clip], check=True)
    tl = {"total_ms": 3000, "beats": [
        {"id": "hook", "start_ms": 0, "duration_ms": 3000,
         "audio": "audio/beat_hook.mp3", "words": []}]}
    (project / "audio" / "timeline.json").write_text(json.dumps(tl))
    (project / "captions.ass").write_text(
        "[Script Info]\nPlayResX: 1080\nPlayResY: 1920\n\n"
        "[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, "
        "MarginV, Effect, Text\n")
    import shutil
    if shutil.which("ffmpeg") is None:
        print("skip: ffmpeg not installed"); return
    cfg = {"accent": "#0CAFDA", "bg": "#1C1C1A", "channel_name": "GitGhost",
           "handle": "@the.gitghost", "outro_cta": "Follow for daily repos",
           "signoff": "another find from the ghost",
           "watermark_path": "brand/assets/gitghost_watermark.png",
           "font_path": "C:/Windows/Fonts/SegUIBlk.ttf"}
    (tmp_path / "brand_config.json").write_text(json.dumps(cfg))
    script = {"beats": [{"id": "hook", "footage": "hero_stars", "camera": "punch_in"}],
              "repo": "https://github.com/x/y", "meta": {"stars": 1}}
    out = render(script, str(project), config_path=str(tmp_path / "brand_config.json"),
                 captions_path=str(project / "captions.ass"))
    info = _ffprobe(out)
    v = info["streams"][0]
    assert (v["width"], v["height"]) == (1080, 1920)
    assert abs(float(info["format"]["duration"]) - 3.0) < 1.5
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest tests/test_render.py -v`
Expected: FAIL with `cannot import name 'render'`

- [ ] **Step 3: Implement brand/outro.py (card generator) + pipeline/render.py**

`brand/outro.py`:
```python
"""Outro card: brand bg, ghost watermark, channel name, CTA, sign-off."""
import os

from PIL import Image, ImageDraw, ImageFont


def _font(path, size):
    if path and os.path.exists(path):
        return ImageFont.truetype(path, size)
    for n in ("C:/Windows/Fonts/ariblk.ttf", "C:/Windows/Fonts/arialbd.ttf"):
        if os.path.exists(n):
            return ImageFont.truetype(n, size)
    return ImageFont.load_default()


def make_outro(config, out_path, size=(1080, 1920)):
    W, H = size
    bg = tuple(int(config["bg"].lstrip("#")[i:i+2], 16) for i in (0, 2, 4))
    accent = tuple(int(config["accent"].lstrip("#")[i:i+2], 16) for i in (0, 2, 4))
    img = Image.new("RGB", (W, H), bg)
    d = ImageDraw.Draw(img)
    # ghost mark, big, centered upper half
    wm = config.get("watermark_path")
    if wm and os.path.exists(wm):
        mark = Image.open(wm).convert("RGBA")
        side = int(W * 0.62)
        mark = mark.resize((side, side), Image.LANCZOS)
        img.paste(mark, ((W - side) // 2, int(H * 0.24)), mark)
    f_name = _font(config.get("font_path"), 110)
    f_cta = _font(config.get("font_path"), 52)
    f_sign = _font(config.get("font_path"), 36)
    name = config.get("channel_name", "GitGhost")
    w = d.textlength(name, font=f_name)
    d.text(((W - w) / 2, H * 0.55), name, font=f_name, fill=accent)
    cta = config.get("outro_cta", "")
    w = d.textlength(cta, font=f_cta)
    d.text(((W - w) / 2, H * 0.66), cta, font=f_cta, fill=(235, 235, 235))
    sign = config.get("signoff", "")
    w = d.textlength(sign, font=f_sign)
    d.text(((W - w) / 2, H * 0.73), sign, font=f_sign, fill=(140, 148, 146))
    img.save(out_path, quality=95)
    return out_path
```

`pipeline/render.py`:
```python
"""FFmpeg assembly: per-beat camera move -> concat -> captions -> audio mix.

Audio: beat mp3s placed on the absolute timeline (adelay), mixed; optional
music (brand/assets/music.mp3) sidechain-ducked under the voice.
Outro beat: brand card image instead of footage.
"""
import json
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from brand.outro import make_outro  # noqa: E402

W, H, FPS = 1080, 1920, 30
MUSIC = os.path.join("brand", "assets", "music.mp3")


def _run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError("ffmpeg failed:\n" + r.stderr[-2000:])


def _camera_filter(camera, dur_s):
    if camera == "punch_in":
        z = "min(1+0.14*on/(%d*%d),1.14)" % (int(dur_s * FPS), FPS)
    elif camera == "pan":
        z = "1.06"
    else:  # hold
        z = "1.04"
    base = ("scale=%d:%d:force_original_aspect_ratio=increase,crop=%d:%d,"
            "zoompan=z='%s':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':"
            "d=%d:s=%dx%d:fps=%d" % (W * 2, H * 2, W * 2, H * 2, z,
                                     int(dur_s * FPS), W, H, FPS))
    if camera == "pan":
        base = base.replace("x='iw/2-(iw/zoom/2)'",
                            "x='(iw-iw/zoom)*on/(%d)'" % int(dur_s * FPS))
    return base


def render(script, project_dir, config_path="brand/config.json", captions_path=None):
    config = json.load(open(config_path, encoding="utf-8"))
    tl = json.load(open(os.path.join(project_dir, "audio", "timeline.json"),
                        encoding="utf-8"))
    captions_path = captions_path or os.path.join(project_dir, "captions.ass")
    out_dir = os.path.join(project_dir, "output")
    os.makedirs(out_dir, exist_ok=True)

    # outro card
    outro_png = os.path.join(out_dir, "outro.png")
    make_outro(config, outro_png)

    # 1) per-beat normalized segment (mp4, exact duration, CFR)
    seg_paths = []
    for i, beat in enumerate(tl["beats"]):
        dur_s = beat["duration_ms"] / 1000.0 + 0.35  # breathing room incl. pause
        seg = os.path.join(out_dir, "seg_%02d.mp4" % i)
        script_beat = next(b for b in script["beats"] if b["id"] == beat["id"])
        if script_beat["footage"] == "outro":
            src_in, vf = ("-loop", "1")  # placeholder; replaced below
            _run(["ffmpeg", "-y", "-v", "quiet", "-loop", "1", "-i", outro_png,
                  "-t", "%.2f" % dur_s, "-r", str(FPS),
                  "-vf", "scale=%d:%d" % (W, H),
                  "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "fast", seg])
        else:
            footage = os.path.join(project_dir, "footage",
                                   script_beat["footage"] + ".webm")
            vf = _camera_filter(script_beat["camera"], dur_s)
            _run(["ffmpeg", "-y", "-v", "quiet", "-i", footage,
                  "-t", "%.2f" % dur_s, "-vf", vf,
                  "-r", str(FPS), "-an",
                  "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "fast", seg])
        seg_paths.append(seg)

    # 2) concat beats
    concat_list = os.path.join(out_dir, "concat.txt")
    with open(concat_list, "w", encoding="utf-8") as f:
        for s in seg_paths:
            f.write("file '%s'\n" % s.replace("\\", "/"))
    body = os.path.join(out_dir, "body.mp4")
    _run(["ffmpeg", "-y", "-v", "quiet", "-f", "concat", "-safe", "0",
          "-i", concat_list, "-c", "copy", body])

    # 3) burn captions
    subbed = os.path.join(out_dir, "subbed.mp4")
    _run(["ffmpeg", "-y", "-v", "quiet", "-i", body, "-vf",
          "subtitles=%s" % captions_path.replace("\\", "/").replace(":", "\\:"),
          "-c:v", "libx264", "-preset", "fast", "-crf", "20",
          "-pix_fmt", "yuv420p", subbed])

    # 4) audio mix: beat mp3s at absolute starts
    amix_inputs, delays = [], []
    for beat in tl["beats"]:
        amix_inputs += ["-i", os.path.join(project_dir, beat["audio"])]
        delays.append("adelay=%d|%d" % (beat["start_ms"], beat["start_ms"]))
    n = len(tl["beats"])
    mix = "[0:a]%s[a0];" % delays[0]
    for j in range(1, n):
        mix += "[%d:a]%s[a%d];" % (j, delays[j], j)
    mix += "".join("[a%d]" % j for j in range(n))
    mix += "amix=inputs=%d:normalize=0,alimiter=limit=0.95[aout]" % n
    voiced = os.path.join(out_dir, "voiced.mp4")
    _run(["ffmpeg", "-y", "-v", "quiet", "-i", subbed, *amix_inputs,
          "-filter_complex", mix, "-map", "0:v", "-map", "[aout]",
          "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-t",
          "%.2f" % (tl["total_ms"] / 1000.0 + 0.4), voiced])

    # 5) optional music bed, ducked (spec: quiet under voice)
    final = os.path.join(out_dir, "final.mp4")
    if os.path.exists(MUSIC):
        _run(["ffmpeg", "-y", "-v", "quiet", "-i", voiced, "-i", MUSIC,
              "-filter_complex",
              "[1:a]volume=0.16,loop=loop=-1:size=2e+09[m];"
              "[0:a][m]sidechaincompress=threshold=0.05:ratio=8:attack=5:release=300[mix];"
              "[mix]alimiter=limit=0.95[aout]",
              "-map", "0:v", "-map", "[aout]", "-c:v", "copy",
              "-c:a", "aac", "-b:a", "192k", "-shortest", final])
    else:
        os.replace(voiced, final)

    for p in seg_paths + [concat_list, body, subbed]:
        try:
            os.remove(p)
        except OSError:
            pass
    return final


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--project", required=True)
    a = ap.parse_args()
    script = json.load(open(os.path.join(a.project, "script.json"), encoding="utf-8"))
    print("final:", render(script, a.project))
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m pytest tests/test_render.py -v`
Expected: PASS (lavfi fixture, no network)

- [ ] **Step 5: Commit**

```bash
git add pipeline/render.py brand/outro.py tests/test_render.py
git commit -m "feat(phase1): ffmpeg render with camera moves, karaoke burn, audio mix"
```

---

### Task 6: post_text.py — captions + hashtags

**Files:**
- Create: `pipeline/post_text.py`
- Test: `tests/test_post_text.py` (pure, offline)

**Interfaces:**
- Consumes: `script.json` (repo, meta, cta_text), `brand/config.json`
- Produces: `write_post_text(script, config, project_dir) -> str` (path to `output/post.md`) containing: YouTube title (≤100 chars), YouTube description, and an Instagram caption ≤2200 chars with 3-6 hashtags (mix of niche + broad: #github #opensource #coding #ai + repo-topic tag).

- [ ] **Step 1: Write the failing test**

`tests/test_post_text.py`:
```python
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from pipeline.post_text import write_post_text

SCRIPT = {
    "repo": "https://github.com/owner/name",
    "meta": {"stars": 47200, "language": "Python", "topic": "ai-agents"},
    "beats": [{"id": "hook", "narration": "Forty-seven thousand devs use this.",
               "footage": "hero_stars", "camera": "punch_in"}],
    "cta_text": "Follow for one killer repo every day",
}
CFG = {"channel_name": "GitGhost", "handle": "@the.gitghost",
       "yt_handle": "@thegitghost", "signoff": "another find from the ghost"}


def test_post_text_limits_and_links(tmp_path):
    out = write_post_text(SCRIPT, CFG, str(tmp_path))
    md = open(out, encoding="utf-8").read()
    assert "owner/name" in md and "47.2k" in md
    yt_title = md.split("YT_TITLE:")[1].split("\n")[0].strip()
    assert len(yt_title) <= 100
    ig = md.split("IG_CAPTION:")[1]
    assert len(ig) <= 2200
    assert md.count("#") >= 3
    assert "@thegitghost" in md and "@the.gitghost" in md
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest tests/test_post_text.py -v`
Expected: FAIL with `cannot import name 'write_post_text'`

- [ ] **Step 3: Implement pipeline/post_text.py**

```python
"""Ready-to-paste post text: YouTube title/description + IG caption."""
import json
import os

BASE_TAGS = ["#github", "#opensource", "#coding", "#programming", "#developer"]


def _fmt_stars(n):
    return "%.1fk" % (n / 1000.0) if n >= 1000 else str(n)


def write_post_text(script, config, project_dir):
    repo_short = script["repo"].replace("https://github.com/", "")
    stars = _fmt_stars(script["meta"].get("stars", 0))
    hook = script["beats"][0]["narration"]

    yt_title = ("%s — %s stars ⭐" % (repo_short.split("/")[-1], stars))[:100]
    yt_desc = (
        "%s\n\nRepo: %s\n%s %s\n\nSubscribe %s for a new repo every day.\n\n"
        "#github %s #opensource" % (hook, script["repo"],
                                    config["signoff"][0].upper() + config["signoff"][1:],
                                    "👻", config["yt_handle"], script["meta"].get("topic", "")))
    topic_tag = "#" + str(script["meta"].get("topic", "ai")).replace("-", "")
    tags = " ".join(BASE_TAGS[:4] + [topic_tag])
    ig_caption = (
        "%s 👻\n\n⭐ %s stars | %s\n🔗 Link in bio — repo: %s\n\n%s\n\n%s\n\n%s"
        % (hook, stars, script["meta"].get("language", ""), repo_short,
           config["outro_cta"] if "outro_cta" in config else script["cta_text"],
           config["signoff"] + " 👻", tags))
    assert len(ig_caption) <= 2200, "IG caption too long"

    out_dir = os.path.join(project_dir, "output")
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "post.md")
    with open(path, "w", encoding="utf-8") as f:
        f.write("YT_TITLE: %s\n\nYT_DESCRIPTION:\n%s\n\nIG_CAPTION:\n%s\n"
                % (yt_title, yt_desc, ig_caption))
    return path


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--project", required=True)
    a = ap.parse_args()
    script = json.load(open(os.path.join(a.project, "script.json"), encoding="utf-8"))
    cfg = json.load(open("brand/config.json", encoding="utf-8"))
    print(write_post_text(script, cfg, a.project))
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `python -m pytest tests/test_post_text.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add pipeline/post_text.py tests/test_post_text.py
git commit -m "feat(phase1): post text generator (YT + IG)"
```

---

### Task 7: quality_gate.py — machine checks before anything ships

**Files:**
- Create: `pipeline/quality_gate.py`
- Test: `tests/test_quality_gate.py` (synthetic good/bad fixtures)

**Interfaces:**
- Consumes: `output/final.mp4`, `output/post.md`, `script.json`, `timeline.json`
- Produces: `run_gate(script, project_dir) -> bool`; on pass writes `output/GATE_PASS`; on failure moves video to `output/FAILED/` + writes `output/gate.log`. Checks (spec §7): resolution == 1080×1920; duration within ±1.5s of `timeline.total_ms/1000 + 0.4`; has audio stream; mean volume in [-35, -5] dB; file decodes cleanly; post.md has YT title ≤100 chars + IG caption ≤2200 chars.

- [ ] **Step 1: Write the failing test**

`tests/test_quality_gate.py`:
```python
import json
import os
import shutil
import subprocess
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))


def _make_clip(path, with_audio=True, seconds=2.0):
    cmd = ["ffmpeg", "-y", "-v", "quiet", "-f", "lavfi",
           "-i", "color=c=red:size=1080x1920:duration=%s" % seconds]
    if with_audio:
        cmd += ["-f", "lavfi", "-i", "sine=frequency=440:duration=%s" % seconds,
                "-c:a", "aac", "-shortest"]
    cmd += ["-c:v", "libx264", "-pix_fmt", "yuv420p", path]
    subprocess.run(cmd, check=True)


def test_gate_passes_good_video(tmp_path):
    from pipeline import quality_gate
    if shutil.which("ffmpeg") is None:
        print("skip: no ffmpeg"); return
    project = tmp_path / "p"
    (project / "output").mkdir(parents=True)
    _make_clip(str(project / "output" / "final.mp4"))
    (project / "output" / "post.md").write_text(
        "YT_TITLE: t\n\nIG_CAPTION: hello #github")
    (project / "script.json").write_text(json.dumps({"repo": "https://github.com/a/b"}))
    (project / "audio").mkdir()
    (project / "audio" / "timeline.json").write_text(
        json.dumps({"total_ms": 1600, "beats": []}))  # 2.0s vs expected 2.0s
    assert quality_gate.run_gate({"repo": "https://github.com/a/b"}, str(project)) is True
    assert (project / "output" / "GATE_PASS").exists()


def test_gate_rejects_wrong_resolution(tmp_path):
    from pipeline import quality_gate
    if shutil.which("ffmpeg") is None:
        print("skip: no ffmpeg"); return
    project = tmp_path / "p"
    (project / "output").mkdir(parents=True)
    bad = str(project / "output" / "final.mp4")
    subprocess.run(["ffmpeg", "-y", "-v", "quiet", "-f", "lavfi",
                    "-i", "color=c=red:size=720x1280:duration=2",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", bad], check=True)
    (project / "output" / "post.md").write_text("YT_TITLE: t\n\nIG_CAPTION: x")
    (project / "audio").mkdir()
    (project / "audio" / "timeline.json").write_text(json.dumps({"total_ms": 1600, "beats": []}))
    (project / "script.json").write_text("{}")
    assert quality_gate.run_gate({}, str(project)) is False
    assert (project / "output" / "FAILED").exists()
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest tests/test_quality_gate.py -v`
Expected: FAIL with `cannot import name 'quality_gate'`

- [ ] **Step 3: Implement pipeline/quality_gate.py**

```python
"""Machine quality gate — full hands-off mode's safety net (spec §7)."""
import json
import os
import re
import shutil
import subprocess

EXPECTED_W, EXPECTED_H = 1080, 1920
DUR_TOLERANCE_S = 1.5


def _probe(path):
    r = subprocess.run(["ffprobe", "-v", "quiet", "-show_streams", "-show_format",
                        "-of", "json", path], capture_output=True, text=True)
    return json.loads(r.stdout or "{}")


def _volume_db(path):
    r = subprocess.run(["ffmpeg", "-i", path, "-af", "volumedetect",
                        "-f", "null", "-"], capture_output=True, text=True)
    m = re.search(r"mean_volume:\s*(-?[\d.]+) dB", r.stderr)
    return float(m.group(1)) if m else None


def run_gate(script, project_dir):
    out = os.path.join(project_dir, "output")
    final = os.path.join(out, "final.mp4")
    log = []

    def fail(msg):
        log.append("FAIL: " + msg)
        failed_dir = os.path.join(out, "FAILED")
        os.makedirs(failed_dir, exist_ok=True)
        if os.path.exists(final):
            shutil.move(final, os.path.join(failed_dir, "final.mp4"))
        with open(os.path.join(out, "gate.log"), "w", encoding="utf-8") as f:
            f.write("\n".join(log))
        return False

    if not os.path.exists(final):
        return fail("final.mp4 missing")
    info = _probe(final)
    streams = info.get("streams", [])
    v = next((s for s in streams if s.get("codec_type") == "video"), None)
    if not v:
        return fail("no video stream")
    if (int(v.get("width", 0)), int(v.get("height", 0))) != (EXPECTED_W, EXPECTED_H):
        return fail("resolution %sx%s != %dx%d" % (v.get("width"), v.get("height"),
                                                   EXPECTED_W, EXPECTED_H))
    if not any(s.get("codec_type") == "audio" for s in streams):
        return fail("no audio stream")
    dur = float(info.get("format", {}).get("duration", 0))
    tl_path = os.path.join(project_dir, "audio", "timeline.json")
    expected = json.load(open(tl_path, encoding="utf-8"))["total_ms"] / 1000.0 + 0.4 \
        if os.path.exists(tl_path) else dur
    if abs(dur - expected) > DUR_TOLERANCE_S:
        return fail("duration %.2fs vs expected %.2fs" % (dur, expected))
    chk = subprocess.run(["ffmpeg", "-v", "error", "-i", final, "-f", "null", "-"],
                         capture_output=True, text=True)
    if chk.stderr.strip():
        return fail("decode errors: " + chk.stderr[:300])
    db = _volume_db(final)
    if db is None or not (-35 <= db <= -5):
        return fail("mean volume %s dB outside [-35, -5]" % db)

    post_path = os.path.join(out, "post.md")
    if os.path.exists(post_path):
        md = open(post_path, encoding="utf-8").read()
        t = re.search(r"YT_TITLE:\s*(.+)", md)
        if not t or len(t.group(1).strip()) > 100:
            return fail("YT title missing or >100 chars")
        ig = md.split("IG_CAPTION:")[-1]
        if len(ig.strip()) > 2200:
            return fail("IG caption >2200 chars")

    with open(os.path.join(out, "GATE_PASS"), "w", encoding="utf-8") as f:
        f.write("ok %.2fs %.fdB\n" % (dur, db or 0))
    return True


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--project", required=True)
    a = ap.parse_args()
    script = json.load(open(os.path.join(a.project, "script.json"), encoding="utf-8"))
    print("GATE:", "PASS" if run_gate(script, a.project) else "FAIL")
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `python -m pytest tests/test_quality_gate.py -v`
Expected: 2 PASS

- [ ] **Step 5: Commit**

```bash
git add pipeline/quality_gate.py tests/test_quality_gate.py
git commit -m "feat(phase1): machine quality gate (resolution/audio/duration/post checks)"
```

---

### Task 8: make_video.py orchestrator + first real video

**Files:**
- Create: `pipeline/make_video.py`
- Test: `tests/test_make_video.py` (dry-run schema pass; full run is the integration deliverable)

**Interfaces:**
- Consumes: every stage module
- Produces: `run(project_dir, stages=None) -> dict` of stage outputs; CLI: `python pipeline/make_video.py --project projects/<name> [--stages capture,voice,captions,render,post_text,gate] [--dry-run]`. Deliverable: first real rendered + gated video for a real trending repo, reviewed by the user.

- [ ] **Step 1: Write the failing test (dry-run)**

`tests/test_make_video.py`:
```python
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

MIN_SCRIPT = {
    "repo": "https://github.com/owner/name",
    "meta": {"stars": 47200, "language": "Python", "topic": "ai"},
    "beats": [
        {"id": "hook", "narration": "Forty-seven thousand devs use this.",
         "footage": "hero_stars", "camera": "punch_in",
         "pacing": {"rate": "-8%", "pause_after_ms": 350}},
        {"id": "cta", "narration": "Save this one.", "footage": "outro",
         "camera": "hold", "pacing": {"rate": "-4%", "pause_after_ms": 0}},
    ],
    "cta_text": "Follow for one killer repo every day",
    "caption_style": "word_pop",
}


def test_dry_run_validates(tmp_path):
    from pipeline import make_video
    project = tmp_path / "p"
    project.mkdir()
    (project / "script.json").write_text(json.dumps(MIN_SCRIPT))
    result = make_video.run(str(project), dry_run=True)
    assert result["ok"] is True and result["stages"] == []
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest tests/test_make_video.py -v`
Expected: FAIL with `cannot import name 'make_video'`

- [ ] **Step 3: Implement pipeline/make_video.py**

```python
"""Orchestrator: script.json -> captured -> voiced -> captioned -> rendered -> gated."""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
ALL_STAGES = ["capture", "voice", "captions", "render", "post_text", "gate"]


def run(project_dir, stages=None, dry_run=False):
    from pipeline.schema import load_and_validate
    script = load_and_validate(os.path.join(project_dir, "script.json"))
    if dry_run:
        return {"ok": True, "stages": []}
    stages = stages or ALL_STAGES
    done = {}
    if "capture" in stages:
        from pipeline.capture import capture_all
        done["capture"] = capture_all(script, project_dir)
    if "voice" in stages:
        from pipeline.voice import synthesize
        done["voice"] = synthesize(script, project_dir)
    if "captions" in stages:
        from pipeline.captions import write_captions
        cfg = json.load(open("brand/config.json", encoding="utf-8"))
        tl = json.load(open(os.path.join(project_dir, "audio", "timeline.json"),
                            encoding="utf-8"))
        done["captions"] = write_captions(tl, script, cfg, project_dir)
    if "render" in stages:
        from pipeline.render import render
        done["render"] = render(script, project_dir)
    if "post_text" in stages:
        from pipeline.post_text import write_post_text
        cfg = json.load(open("brand/config.json", encoding="utf-8"))
        done["post_text"] = write_post_text(script, cfg, project_dir)
    if "gate" in stages:
        from pipeline.quality_gate import run_gate
        done["gate"] = run_gate(script, project_dir)
        if not done["gate"]:
            return {"ok": False, "stages": stages, "detail": done}
    return {"ok": True, "stages": stages, "detail": {k: str(v)[:120] for k, v in done.items()}}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--project", required=True)
    ap.add_argument("--stages", default=",".join(ALL_STAGES))
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    print(json.dumps(run(a.project, a.stages.split(",") if not a.dry_run else None,
                         dry_run=a.dry_run), indent=2, default=str))
```

- [ ] **Step 4: Run tests**

Run: `python -m pytest tests/ -v`
Expected: ALL PASS (full offline suite green)

- [ ] **Step 5: First real video — the Phase 1 deliverable**

1. Pick a trending repo (agent researches GitHub trending, writes `projects/<name>/script.json` following `style/STYLE_GUIDE.md` — every rule, real numbers)
2. Run: `python pipeline/make_video.py --project projects/<name>`
3. Expected: `output/GATE_PASS` exists; `output/final.mp4` ≈ 40s, 1080×1920; `output/post.md` filled
4. User watches `final.mp4` → feedback loop on style before Phase 2 wiring

- [ ] **Step 6: Commit**

```bash
git add pipeline/make_video.py tests/test_make_video.py
git commit -m "feat(phase1): orchestrator + first real video deliverable"
```

---

## Execution Notes

- Run tests from workspace root: `python -m pytest tests/ -v`
- Network-required steps (real capture, real TTS, real render of a real repo) are smoke/deliverable steps, never part of the offline unit suite
- If `playwright install chromium` or `winget install Gyan.FFmpeg` is pending, run `python setup/setup_check.py` first — it names the exact missing piece
