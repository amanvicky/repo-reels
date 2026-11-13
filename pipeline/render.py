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
    # NB: zoompan d=N duplicates EACH input frame N times, so a video input
    # freezes on frame 0 and the "on" counter outruns the -t window. With
    # d=1 after fps normalization, "on" is the global output frame index
    # (verified frame-by-frame), so the camera move spans the beat.
    frames = int(dur_s * FPS)
    if camera == "punch_in":
        z = "min(1+0.14*on/%d,1.14)" % frames
    elif camera == "pan":
        z = "1.06"
    else:  # hold
        z = "1.04"
    base = ("scale=%d:%d:force_original_aspect_ratio=increase,crop=%d:%d,"
            "fps=%d,zoompan=z='%s':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':"
            "d=1:s=%dx%d:fps=%d" % (W * 2, H * 2, W * 2, H * 2, FPS, z,
                                    W, H, FPS))
    if camera == "pan":
        base = base.replace("x='iw/2-(iw/zoom/2)'",
                            "x='(iw-iw/zoom)*on/(%d)'" % frames)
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
    # Segment k spans exactly its timeline slot (start_k -> start_{k+1}); the
    # last beat carries the +0.4s tail. This keeps video, audio (adelay) and
    # burned captions on ONE timeline — no cumulative drift. The pause after
    # each beat's voice plays out inside its own segment, like a human cut.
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
            _run(["ffmpeg", "-y", "-v", "error", "-loop", "1", "-i", outro_png,
                  "-t", "%.2f" % dur_s, "-r", str(FPS),
                  "-vf", "scale=%d:%d" % (W, H),
                  "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "fast", seg])
        else:
            footage = os.path.join(project_dir, "footage",
                                   script_beat["footage"] + ".webm")
            vf = _camera_filter(script_beat["camera"], dur_s)
            # skip the page-load tail at the start of every capture (capture.py
            # settles the page for ~1s before motion; trim 1.2s to be safe —
            # DURATIONS there are sized so slot + 1.2 always fits the clip)
            _run(["ffmpeg", "-y", "-v", "error", "-ss", "1.2", "-i", footage,
                  "-t", "%.2f" % dur_s, "-vf", vf,
                  "-r", str(FPS), "-an",
                  "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "fast", seg])
        seg_paths.append(seg)

    # 2) concat beats
    # NB: the concat demuxer resolves relative paths against the LIST FILE's
    # directory, so write bare filenames — segments live next to concat.txt.
    concat_list = os.path.join(out_dir, "concat.txt")
    with open(concat_list, "w", encoding="utf-8") as f:
        for s in seg_paths:
            f.write("file '%s'\n" % os.path.basename(s))
    body = os.path.join(out_dir, "body.mp4")
    _run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0",
          "-i", concat_list, "-c", "copy", body])

    # 3) burn captions
    # NB: the filename must be single-quoted at the filtergraph level; the
    # graph parser eats a bare "\" escape, so 'C\:/...' survives to the
    # subtitles option parser, which then unescapes the colon. This also
    # covers spaces in paths (e.g. "Instagram- Videos/...").
    subbed = os.path.join(out_dir, "subbed.mp4")
    _run(["ffmpeg", "-y", "-v", "error", "-i", body, "-vf",
          "subtitles='%s'" % captions_path.replace("\\", "/").replace(":", "\\:"),
          "-c:v", "libx264", "-preset", "fast", "-crf", "20",
          "-pix_fmt", "yuv420p", subbed])

    # 4) audio mix: beat mp3s at absolute starts
    # NB: input 0 (the burned video) has NO audio stream — segments are made
    # with -an — so beat mp3s are inputs 1..n: beat j binds to [j+1:a].
    # (The plan's "[0:a]" + "[j:a]" indexing matched no streams / was
    # off-by-one: it dropped the last mp3 and shifted every delay.)
    amix_inputs, delays = [], []
    for beat in tl["beats"]:
        amix_inputs += ["-i", os.path.join(project_dir, beat["audio"])]
        delays.append("adelay=%d|%d" % (beat["start_ms"], beat["start_ms"]))
    n = len(tl["beats"])
    mix = ""
    for j in range(n):
        mix += "[%d:a]%s[a%d];" % (j + 1, delays[j], j)
    mix += "".join("[a%d]" % j for j in range(n))
    mix += "amix=inputs=%d:normalize=0,alimiter=limit=0.95[aout]" % n
    voiced = os.path.join(out_dir, "voiced.mp4")
    _run(["ffmpeg", "-y", "-v", "error", "-i", subbed, *amix_inputs,
          "-filter_complex", mix, "-map", "0:v", "-map", "[aout]",
          "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-t",
          "%.2f" % (tl["total_ms"] / 1000.0 + 0.4), voiced])

    # 5) optional music bed, ducked (spec: quiet under voice)
    final = os.path.join(out_dir, "final.mp4")
    if os.path.exists(MUSIC):
        _run(["ffmpeg", "-y", "-v", "error", "-i", voiced, "-i", MUSIC,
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
