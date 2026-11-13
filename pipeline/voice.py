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
PAUSE_FILLER_MS = 120  # reserved lead-in padding; NOT added to the timeline cursor


def _parse_rate(rate: str) -> str:
    return rate if re.match(r"^[+-]\d+%$", rate or "") else "+0%"


async def _synth_one(text, rate, out_path):
    # edge-tts 7.x defaults to boundary="SentenceBoundary" (chunks would carry
    # type "SentenceBoundary"); the timeline.json contract needs per-word
    # timings, so WordBoundary must be requested explicitly.
    com = edge_tts.Communicate(text, VOICE, rate=_parse_rate(rate),
                               boundary="WordBoundary")
    words = []
    with open(out_path, "wb") as f:
        async for chunk in com.stream():
            if chunk["type"] == "audio":
                f.write(chunk["data"])
            elif chunk["type"] == "WordBoundary":
                words.append({"w": chunk["text"], "t_ms": int(chunk["offset"]) // 10000})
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


def build_timeline(script, synth, project_dir=None):
    """Pure: absolute beat starts = prev start + prev duration + prev pause."""
    beats_out, cursor = [], 0
    for b in script["beats"]:
        s = synth[b["id"]]
        if s.get("path"):
            base = project_dir if project_dir else os.curdir
            audio = os.path.relpath(s["path"], base).replace("\\", "/")
        else:
            audio = ""  # offline fixtures may omit "path"
        beats_out.append({
            "id": b["id"], "start_ms": cursor,
            "duration_ms": s["duration_ms"],
            "audio": audio,
            "words": s["words"],
        })
        cursor += s["duration_ms"] + int(b.get("pacing", {}).get("pause_after_ms", 0))
    return {"total_ms": cursor, "beats": beats_out}


def synthesize(script, project_dir):
    audio_dir = os.path.join(project_dir, "audio")
    os.makedirs(audio_dir, exist_ok=True)
    synth = asyncio.run(_synth_all(script, audio_dir))
    tl = build_timeline(script, synth, project_dir)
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
