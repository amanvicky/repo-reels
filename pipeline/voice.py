"""Voice synthesis — the ONLY module that touches a TTS provider.

Two providers, chosen automatically:
  1. ElevenLabs (human-grade) — active when secrets/elevenlabs_key.json exists
     {"api_key": "..."}; word timings come from the with-timestamps endpoint.
  2. edge-tts (free fallback) — sentence-chunked synthesis: each sentence gets
     its own rate/pitch variation and a real gap, so delivery breathes like a
     person instead of a flat TTS read.

Timeline contract (unchanged): timeline.json = {total_ms, beats:[{id,
start_ms, duration_ms, audio, words:[{w, t_ms}]}]} — t_ms relative to beat start.
"""
import asyncio
import base64
import hashlib
import json
import os
import re
import subprocess
import time
import urllib.request

import edge_tts

VOICE = "en-US-AndrewMultilingualNeural"
EL_VOICE_ID = "pNInz6obpgDQGcFmaJgB"   # ElevenLabs "Adam" — deep, natural
EL_MODEL = "eleven_turbo_v2_5"
SCOPE = "https://www.googleapis.com/auth/youtube.upload"  # (unused here; docs)

SENT_SPLIT = re.compile(r"(?<=[.!?])\s+")
CHUNK_GAP_MS = 190          # breath between sentences inside a beat
# deterministic per-chunk delivery variance (no randomness — renders are stable)
PITCH_CYCLE = ["+0Hz", "+4Hz", "-3Hz", "+2Hz"]
RATE_CYCLE = [0, 4, -3, 6]  # percent added to the beat's base rate


def _key_file():
    p = os.path.join("secrets", "elevenlabs_key.json")
    if os.path.exists(p):
        try:
            return json.load(open(p, encoding="utf-8")).get("api_key")
        except Exception:
            return None
    return None


def _chunks(text):
    parts = [p.strip() for p in SENT_SPLIT.split(text or "") if p.strip()]
    return parts or [(text or "").strip()]


def _varied(base_rate, beat_id, idx):
    """Deterministic rate/pitch per sentence chunk."""
    seed = int(hashlib.md5((beat_id + str(idx)).encode()).hexdigest(), 16)
    r = re.match(r"^([+-]?\d+)%$", base_rate or "+0%")
    base = int(r.group(1)) if r else 0
    rate = "%+d%%" % (base + RATE_CYCLE[seed % len(RATE_CYCLE)])
    return rate, PITCH_CYCLE[seed % len(PITCH_CYCLE)]


def _run_ffmpeg(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError("ffmpeg failed: " + r.stderr[-1500:])


def _duration_ms(mp3_path):
    try:
        r = subprocess.run(["ffprobe", "-v", "quiet", "-show_entries",
                            "format=duration", "-of", "csv=p=0", mp3_path],
                           capture_output=True, text=True)
        return int(float(r.stdout.strip()) * 1000)
    except Exception:
        return int(os.path.getsize(mp3_path) / 16)  # rough mp3 fallback


def _silence_mp3(path, ms, audio_dir):
    _run_ffmpeg(["ffmpeg", "-y", "-v", "error", "-f", "lavfi",
                 "-i", "anullsrc=r=24000:cl=mono", "-t", "%.3f" % (ms / 1000.0),
                 "-c:a", "libmp3lame", "-b:a", "48k", path])


def _concat(parts, out_path, audio_dir):
    """parts: list of file paths -> single mp3 via concat demuxer."""
    if len(parts) == 1:
        os.replace(parts[0], out_path)
        return
    lst = out_path + ".txt"
    with open(lst, "w", encoding="utf-8") as f:
        for p in parts:
            f.write("file '%s'\n" % os.path.abspath(p).replace("\\", "/"))
    _run_ffmpeg(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0",
                 "-i", lst, "-c:a", "libmp3lame", "-b:a", "48k",
                 "-ar", "24000", out_path])
    os.remove(lst)


def _edge_chunk(text, rate, pitch, out_path, attempts=7):
    """Synthesize one sentence. The endpoint drops connections at random
    (NoAudioReceived), so each attempt opens a fresh request and retries —
    with real exponential backoff, because bursts of calls get throttled."""
    import time

    last_err = None
    for attempt in range(attempts):
        async def go():
            com = edge_tts.Communicate(text, VOICE, rate=rate, pitch=pitch,
                                       boundary="WordBoundary")
            words = []
            with open(out_path, "wb") as f:
                async for chunk in com.stream():
                    if chunk["type"] == "audio":
                        f.write(chunk["data"])
                    elif chunk["type"] == "WordBoundary":
                        words.append({"w": chunk["text"],
                                      "t_ms": int(chunk["offset"]) // 10000})
            return words
        try:
            return asyncio.run(go())
        except Exception as e:  # noqa: BLE001 — retry any transport hiccup
            last_err = e
            time.sleep(min(1.5 * 2 ** attempt, 20.0))  # 1.5s..20s backoff
    raise last_err


def _eleven_chunk(text, out_path):
    key = _key_file()
    url = ("https://api.elevenlabs.io/v1/text-to-speech/%s/with-timestamps"
           "?output_format=mp3_44100_128" % EL_VOICE_ID)
    req = urllib.request.Request(
        url, data=json.dumps({"text": text, "model_id": EL_MODEL}).encode(),
        headers={"xi-api-key": key, "Content-Type": "application/json"})
    resp = json.loads(urllib.request.urlopen(req, timeout=60).read())
    with open(out_path, "wb") as f:
        f.write(base64.b64decode(resp["audio_base64"]))
    al = resp.get("alignment", {})
    words, buf, start = [], "", None
    for ch, t in zip(al.get("characters", []),
                     al.get("character_start_times_seconds", [])):
        if ch.isspace():
            if buf:
                words.append({"w": buf, "t_ms": int(start * 1000)})
                buf, start = "", None
        else:
            if start is None:
                start = t
            buf += ch
    if buf:
        words.append({"w": buf, "t_ms": int(start * 1000)})
    return words


def _synth_beat(beat, audio_dir):
    """Chunked synthesis for one beat -> (beat_mp3, words, duration_ms)."""
    bid = beat["id"]
    base_rate = beat.get("pacing", {}).get("rate", "+0%")
    sentences = _chunks(beat["narration"])
    eleven = _key_file() is not None
    parts, words = [], []
    cursor = 0
    for i, sent in enumerate(sentences):
        cpath = os.path.join(audio_dir, "chunk_%s_%d.mp3" % (bid, i))
        if eleven:
            w = _eleven_chunk(sent, cpath)
        else:
            rate, pitch = _varied(base_rate, bid, i)
            time.sleep(0.6)  # pace the endpoint — bursts get throttled
            w = _edge_chunk(sent, rate, pitch, cpath)
        for word in w:
            words.append({"w": word["w"], "t_ms": cursor + word["t_ms"]})
        cdur = _duration_ms(cpath)
        parts.append(cpath)
        cursor += cdur
        if i < len(sentences) - 1:
            gap_path = os.path.join(audio_dir, "_gap_%dms.mp3" % CHUNK_GAP_MS)
            if not os.path.exists(gap_path):
                _silence_mp3(gap_path, CHUNK_GAP_MS, audio_dir)
            parts.append(gap_path)
            cursor += CHUNK_GAP_MS
    out = os.path.join(audio_dir, "beat_%s.mp3" % bid)
    _concat(parts, out, audio_dir)
    for p in parts:
        if p != out and os.path.basename(p).startswith("chunk_"):
            try:
                os.remove(p)
            except OSError:
                pass
    return out, words, _duration_ms(out)


def _synth_all(script, audio_dir):
    out = {}
    for b in script["beats"]:
        path, words, dur = _synth_beat(b, audio_dir)
        out[b["id"]] = {"duration_ms": dur, "words": words, "path": path}
    return out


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
    synth = _synth_all(script, audio_dir)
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
