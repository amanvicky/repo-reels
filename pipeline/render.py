"""Render v3 — scene-based assembly (typography-first).

Each beat becomes a sequence of scenes from script.json:
  {"type": "text",    "text": "META JUST OPEN-SOURCED"}   kinetic typography
  {"type": "stat",    "number": 27300, "label": "github stars"}
  {"type": "product", "footage": "hero_stars", "crop": [x, y, w, h]}
  {"type": "card"}                                        brand outro card
The beat's timeline slot is split equally across its scenes. Captions burn
only inside "product" windows (kinetic scenes already show the words big).
Audio: beat mp3s at absolute starts; music bed ducks under (if present).
"""
import json
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from brand.outro import make_outro  # noqa: E402
from pipeline import scenes  # noqa: E402

W, H, FPS = 1080, 1920, 30
MUSIC = os.path.join("brand", "assets", "music.mp3")
DEFAULT_CROP = [0, 340, 1080, 1580]  # safe full-frame-ish crop of the capture


def _run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError("ffmpeg failed:\n" + r.stderr[-2000:])


def _clamp_crop(crop):
    x, y, w, h = crop
    x = max(0, min(x, W - 1))
    y = max(0, min(y, 1920 - 1))
    w = min(w, 1080 - x, 1080)
    h = min(h, 1920 - y, 1920)
    return [x, y, w, h]


def _plan_beat_scenes(script_beat):
    """Scenes for one beat, with sane defaults from narration/footage."""
    if script_beat.get("scenes"):
        return script_beat["scenes"]
    first_words = " ".join(script_beat.get("narration", "").split()[:4]).upper()
    return [{"type": "text", "text": first_words},
            {"type": "product", "footage": script_beat["footage"],
             "crop": DEFAULT_CROP}]


def render(script, project_dir, config_path="brand/config.json", captions_path=None):
    config = json.load(open(config_path, encoding="utf-8"))
    tl = json.load(open(os.path.join(project_dir, "audio", "timeline.json"),
                        encoding="utf-8"))
    captions_path = captions_path or os.path.join(project_dir, "captions.ass")
    out_dir = os.path.join(project_dir, "output")
    os.makedirs(out_dir, exist_ok=True)
    accent = tuple(int(config.get("accent", "#0AA1C0").lstrip("#")[i:i + 2], 16)
                   for i in (0, 2, 4))

    outro_png = os.path.join(out_dir, "outro.png")
    make_outro(config, outro_png)

    starts = [b["start_ms"] for b in tl["beats"]]
    total_ms = tl["total_ms"]

    # per-clip skip offsets written by capture (nav + load + priming sweep)
    trims = {}
    meta_path = os.path.join(project_dir, "footage", "capture_meta.json")
    if os.path.exists(meta_path):
        try:
            trims = json.load(open(meta_path, encoding="utf-8")).get("trim_s", {})
        except (OSError, ValueError):
            trims = {}

    # 1) plan scenes + slot split; collect caption windows
    plan = []            # (clip_path, scene_meta)
    caption_windows = []
    clip_i = 0
    for i, beat in enumerate(tl["beats"]):
        if i + 1 < len(tl["beats"]):
            seg_ms = starts[i + 1] - starts[i]
        else:
            seg_ms = (total_ms + 400) - starts[i]
        script_beat = next(b for b in script["beats"] if b["id"] == beat["id"])
        if script_beat["footage"] == "outro":
            scene_list = [{"type": "card"}]
        else:
            scene_list = _plan_beat_scenes(script_beat)
        per = seg_ms / len(scene_list) / 1000.0
        for j, sc in enumerate(scene_list):
            dur_s = per
            seg_start_ms = starts[i] + int(j * per * 1000)
            clip = os.path.join(out_dir, "scene_%02d.mp4" % clip_i)
            stype = sc["type"]
            if stype == "text":
                scenes.text_scene(clip, dur_s,
                                  [{"text": sc["text"], "start": 0.0,
                                    "accent": True}], accent=accent)
            elif stype == "statement":
                scenes.text_scene(clip, dur_s,
                                  [{"text": sc["text"], "start": 0.0,
                                    "accent": True}], accent=accent)
            elif stype == "logo":
                scenes.logo_scene(clip, dur_s, config, accent=accent)
            elif stype == "ghost":
                scenes.ghost_scene(clip, dur_s, pose=sc.get("pose", "hover"),
                                   scale=sc.get("scale", 1.0), accent=accent)
                caption_windows.append(
                    (seg_start_ms, seg_start_ms + int(dur_s * 1000)))
            elif stype == "stat":
                scenes.stat_scene(clip, dur_s, int(sc["number"]),
                                  sc.get("label", "github stars"), accent=accent)
            elif stype == "product":
                footage = os.path.join(project_dir, "footage",
                                       sc["footage"] + ".webm")
                scenes.product_scene(clip, footage,
                                     _clamp_crop(sc.get("crop", DEFAULT_CROP)),
                                     dur_s, push=sc.get("push", 1.12),
                                     trim_s=trims.get(sc["footage"], 1.2))
                caption_windows.append(
                    (seg_start_ms, seg_start_ms + int(dur_s * 1000)))
            else:  # card
                z = "min(1+0.05*on/%d,1.05)" % max(1, int(dur_s * FPS))
                fc = ("[0:v]fps=%d,zoompan=z='%s':x='iw/2-(iw/zoom/2)':"
                      "y='ih/2-(ih/zoom/2)':d=1:s=%dx%d:fps=%d,"
                      "eq=contrast=1.03,format=yuv420p[vout]"
                      % (FPS, z, W, H, FPS))
                _run(["ffmpeg", "-y", "-v", "error", "-loop", "1",
                      "-i", outro_png, "-filter_complex", fc, "-map", "[vout]",
                      "-t", "%.2f" % dur_s, "-r", str(FPS), "-an",
                      "-c:v", "libx264", "-pix_fmt", "yuv420p",
                      "-preset", "fast", clip])
            plan.append(clip)
            clip_i += 1

    # 2) captions only inside product windows
    from pipeline.captions import write_captions
    write_captions(tl, script, config, project_dir,
                   windows=caption_windows or None)

    # 3) concat all scenes
    # NB: concat demuxer resolves relative paths against the LIST FILE's dir
    concat_list = os.path.join(out_dir, "concat.txt")
    with open(concat_list, "w", encoding="utf-8") as f:
        for s in plan:
            f.write("file '%s'\n" % os.path.basename(s))
    body = os.path.join(out_dir, "body.mp4")
    _run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0",
          "-i", concat_list, "-c", "copy", body])

    # 4) animated progress bar
    total_s = (total_ms + 400) / 1000.0
    barred = os.path.join(out_dir, "barred.mp4")
    _run(["ffmpeg", "-y", "-v", "error", "-i", body, "-vf",
          "drawbox=x=0:y=0:w='iw*t/%.2f':h=7:color=%s@1.0:t=fill"
          % (total_s, config.get("accent", "#0AA1C0")),
          "-c:v", "libx264", "-preset", "fast", "-crf", "20",
          "-pix_fmt", "yuv420p", barred])

    # 5) burn captions last — only when something is captioned (intro videos
    # with no product/ghost windows skip the pass entirely)
    # NB: single-quote the path at filtergraph level (graph parser eats a bare
    # "\" escape; the quotes let the subtitles parser unescape the colon).
    subbed = os.path.join(out_dir, "subbed.mp4")
    if caption_windows:
        _run(["ffmpeg", "-y", "-v", "error", "-i", barred, "-vf",
              "subtitles='%s'" % captions_path.replace("\\", "/").replace(":", "\\:"),
              "-c:v", "libx264", "-preset", "fast", "-crf", "20",
              "-pix_fmt", "yuv420p", subbed])
    else:
        subbed = barred

    # 6) audio mix: beat mp3s at absolute starts (beat j = input j+1; input 0
    # is the burned video and carries no audio)
    amix_inputs, delays = [], []
    for beat in tl["beats"]:
        amix_inputs += ["-i", os.path.join(project_dir, beat["audio"])]
        delays.append("adelay=%d|%d" % (beat["start_ms"], beat["start_ms"]))
    n = len(tl["beats"])
    mix = "[1:a]%s[a0];" % delays[0]
    for j in range(1, n):
        mix += "[%d:a]%s[a%d];" % (j + 1, delays[j], j)
    mix += "".join("[a%d]" % j for j in range(n))
    mix += "amix=inputs=%d:normalize=0,alimiter=limit=0.95[aout]" % n
    voiced = os.path.join(out_dir, "voiced.mp4")
    _run(["ffmpeg", "-y", "-v", "error", "-i", subbed, *amix_inputs,
          "-filter_complex", mix, "-map", "0:v", "-map", "[aout]",
          "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-t",
          "%.2f" % total_s, voiced])

    # 7) optional music bed, ducked (drop brand/assets/music.mp3 in to enable)
    final = os.path.join(out_dir, "final.mp4")
    if os.path.exists(MUSIC):
        _run(["ffmpeg", "-y", "-v", "error", "-i", voiced, "-i", MUSIC,
              "-filter_complex",
              "[1:a]volume=0.15,aloop=loop=-1:size=2e+09[m];"
              "[0:a][m]sidechaincompress=threshold=0.06:ratio=10:attack=8:release=350[mix];"
              "[mix]alimiter=limit=0.95[aout]",
              "-map", "0:v", "-map", "[aout]", "-c:v", "copy",
              "-c:a", "aac", "-b:a", "192k", "-shortest", final])
    else:
        os.replace(voiced, final)

    for p in plan + [concat_list, body, barred, subbed]:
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
