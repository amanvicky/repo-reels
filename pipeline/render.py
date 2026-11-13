"""FFmpeg assembly v2 — the "designed" look.

Per repo beat: dark stage -> real footage in a browser-chrome frame ->
optional spotlight highlight -> grade + fade-in. Outro: brand card with a
slow push. Timeline math unchanged (segments span exact slots -> audio,
captions and video share one timeline). Captions burn last, on top.
"""
import json
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from brand.outro import make_outro  # noqa: E402
from pipeline import overlays  # noqa: E402

W, H, FPS = 1080, 1920, 30
VIEW = (1080, 1528)          # viewport area inside the browser frame
VIEW_Y = 242                 # viewport top on the canvas (150 + 92 chrome bar)
MUSIC = os.path.join("brand", "assets", "music.mp3")
SPOTLIGHTS = {               # footage type -> spotlight center (canvas coords)
    "hero_stars": (810, 620),
}


def _run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError("ffmpeg failed:\n" + r.stderr[-2000:])


def _camera_filter(camera, dur_s):
    frames = max(1, int(dur_s * FPS))
    if camera == "punch_in":
        z = "min(1+0.14*on/%d,1.14)" % frames
    elif camera == "pan":
        z = "1.06"
    else:  # hold
        z = "1.04"
    base = ("fps=%d,zoompan=z='%s':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':"
            "d=1:s=%dx%d:fps=%d" % (FPS, z, VIEW[0], VIEW[1], FPS))
    if camera == "pan":
        base = base.replace("x='iw/2-(iw/zoom/2)'",
                            "x='(iw-iw/zoom)*on/(%d)'" % frames)
    return base


def _grade(vlabel, out_label, fade=True):
    f = "%seq=contrast=1.05:saturation=1.12" % vlabel
    if fade:
        f += ",fade=t=in:st=0:d=0.18"
    return f + ",format=yuv420p[%s]" % out_label


def _build_repo_segment(seg, footage, camera, dur_s, overlays_dir,
                        footage_type, accent):
    """Dark stage + footage in browser chrome (+ spotlight) + grade."""
    chrome = os.path.join(overlays_dir, "chrome.png")
    if not os.path.exists(chrome):
        overlays.browser_frame(accent=accent).save(chrome)
    inputs = ["-f", "lavfi", "-i", "color=c=0x1C1C1A:s=%dx%d:d=%.2f:r=%d"
              % (W, H, dur_s, FPS),
              "-ss", "1.2", "-i", footage,
              "-i", chrome]
    spot = SPOTLIGHTS.get(footage_type)
    spot_png = None
    if spot:
        spot_png = os.path.join(overlays_dir, "spot_%s.png" % footage_type)
        if not os.path.exists(spot_png):
            overlays.spotlight(*spot).save(spot_png)
        inputs += ["-i", spot_png]
    # skip the page-load tail at the start of every capture (capture.py
    # settles ~1s before motion; 1.2s trim is safe — DURATIONS are sized for it)
    fc = ("[1:v]%s[vfit];" % _camera_filter(camera, dur_s) +
          "[0:v][vfit]overlay=0:%d[base];" % VIEW_Y +
          "[base][2:v]overlay=0:0[framed]")
    last_in, last_lbl = 2, "framed"
    if spot:
        fc += ";[%s][3:v]overlay=0:0[vpre]" % last_lbl
        last_in, last_lbl = 3, "vpre"
    fc += ";" + _grade("[%s]" % last_lbl, "vout")
    _run(["ffmpeg", "-y", "-v", "error", *inputs,
          "-filter_complex", fc, "-map", "[vout]",
          "-t", "%.2f" % dur_s, "-r", str(FPS), "-an",
          "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "fast", seg])


def _build_card_segment(seg, outro_png, dur_s, camera):
    """Brand card with a slow push-in (never fully static)."""
    if camera == "punch_in":
        z = "min(1+0.10*on/%d,1.10)" % max(1, int(dur_s * FPS))
    else:
        z = "min(1+0.05*on/%d,1.05)" % max(1, int(dur_s * FPS))
    fc = ("[0:v]fps=%d,zoompan=z='%s':x='iw/2-(iw/zoom/2)':"
          "y='ih/2-(ih/zoom/2)':d=1:s=%dx%d:fps=%d,"
          "eq=contrast=1.03,fade=t=in:st=0:d=0.25,format=yuv420p[vout]"
          % (FPS, z, W, H, FPS))
    _run(["ffmpeg", "-y", "-v", "error", "-loop", "1", "-i", outro_png,
          "-filter_complex", fc, "-map", "[vout]",
          "-t", "%.2f" % dur_s, "-r", str(FPS), "-an",
          "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "fast", seg])


def render(script, project_dir, config_path="brand/config.json", captions_path=None):
    config = json.load(open(config_path, encoding="utf-8"))
    tl = json.load(open(os.path.join(project_dir, "audio", "timeline.json"),
                        encoding="utf-8"))
    captions_path = captions_path or os.path.join(project_dir, "captions.ass")
    out_dir = os.path.join(project_dir, "output")
    os.makedirs(out_dir, exist_ok=True)
    accent = config.get("accent", "#0AA1C0")

    outro_png = os.path.join(out_dir, "outro.png")
    make_outro(config, outro_png)

    # 1) per-beat segments spanning exact timeline slots (see plan: one
    #    timeline for video, audio and captions — no cumulative drift)
    starts = [b["start_ms"] for b in tl["beats"]]
    total_ms = tl["total_ms"]
    seg_paths = []
    for i, beat in enumerate(tl["beats"]):
        if i + 1 < len(tl["beats"]):
            seg_ms = starts[i + 1] - starts[i]
        else:
            seg_ms = (total_ms + 400) - starts[i]
        dur_s = seg_ms / 1000.0
        seg = os.path.join(out_dir, "seg_%02d.mp4" % i)
        script_beat = next(b for b in script["beats"] if b["id"] == beat["id"])
        if script_beat["footage"] == "outro":
            _build_card_segment(seg, outro_png, dur_s, script_beat["camera"])
        else:
            footage = os.path.join(project_dir, "footage",
                                   script_beat["footage"] + ".webm")
            _build_repo_segment(seg, footage, script_beat["camera"], dur_s,
                                out_dir, script_beat["footage"], accent)
        seg_paths.append(seg)

    # 2) concat beats (hard cuts with 0.18s fade-ins — sync-safe; the motion
    #    and grade carry the style)
    # NB: the concat demuxer resolves relative paths against the LIST FILE's
    # directory, so write bare filenames.
    concat_list = os.path.join(out_dir, "concat.txt")
    with open(concat_list, "w", encoding="utf-8") as f:
        for s in seg_paths:
            f.write("file '%s'\n" % os.path.basename(s))
    body = os.path.join(out_dir, "body.mp4")
    _run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0",
          "-i", concat_list, "-c", "copy", body])

    # 3) animated progress bar (drawbox width follows wall-clock t)
    total_s = (total_ms + 400) / 1000.0
    barred = os.path.join(out_dir, "barred.mp4")
    _run(["ffmpeg", "-y", "-v", "error", "-i", body, "-vf",
          "drawbox=x=0:y=0:w='iw*t/%.2f':h=8:color=%s@1.0:t=fill" % (total_s, accent),
          "-c:v", "libx264", "-preset", "fast", "-crf", "20",
          "-pix_fmt", "yuv420p", barred])

    # 4) burn captions last (stay sharp on top of everything)
    # NB: the filename must be single-quoted at the filtergraph level; the
    # graph parser eats a bare "\" escape, so 'C\:/...' survives to the
    # subtitles option parser, which then unescapes the colon.
    subbed = os.path.join(out_dir, "subbed.mp4")
    _run(["ffmpeg", "-y", "-v", "error", "-i", barred, "-vf",
          "subtitles='%s'" % captions_path.replace("\\", "/").replace(":", "\\:"),
          "-c:v", "libx264", "-preset", "fast", "-crf", "20",
          "-pix_fmt", "yuv420p", subbed])

    # 5) audio mix: beat mp3s at absolute starts (input 0 has no audio)
    amix_inputs, delays = [], []
    for beat in tl["beats"]:
        amix_inputs += ["-i", os.path.join(project_dir, beat["audio"])]
        delays.append("adelay=%d|%d" % (beat["start_ms"], beat["start_ms"]))
    n = len(tl["beats"])
    # beat mp3s are inputs 1..n (input 0 = the burned video, no audio):
    # beat j binds to input j+1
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

    # 6) optional music bed, ducked (drop brand/assets/music.mp3 in to enable)
    final = os.path.join(out_dir, "final.mp4")
    if os.path.exists(MUSIC):
        _run(["ffmpeg", "-y", "-v", "error", "-i", voiced, "-i", MUSIC,
              "-filter_complex",
              "[1:a]volume=0.16,aloop=loop=-1:size=2e+09[m];"
              "[0:a][m]sidechaincompress=threshold=0.05:ratio=8:attack=5:release=300[mix];"
              "[mix]alimiter=limit=0.95[aout]",
              "-map", "0:v", "-map", "[aout]", "-c:v", "copy",
              "-c:a", "aac", "-b:a", "192k", "-shortest", final])
    else:
        os.replace(voiced, final)

    for p in seg_paths + [concat_list, body, barred, subbed]:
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
