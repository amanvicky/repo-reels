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
    from pipeline.render import render

    project = tmp_path / "proj"
    (project / "footage").mkdir(parents=True)
    (project / "audio").mkdir()
    # 3s lavfi color clip stands in for real footage
    clip = str(project / "footage" / "hero_stars.webm")
    subprocess.run(["ffmpeg", "-y", "-v", "quiet", "-f", "lavfi",
                    "-i", "color=c=navy:size=540x960:duration=3",
                    "-c:v", "libvpx", clip], check=True)
    # beat mp3 stand-in (voice.py output) referenced by the timeline below
    subprocess.run(["ffmpeg", "-y", "-v", "quiet", "-f", "lavfi",
                    "-i", "sine=frequency=440:duration=3",
                    "-c:a", "libmp3lame",
                    str(project / "audio" / "beat_hook.mp3")], check=True)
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
    script = {"beats": [{"id": "hook", "footage": "hero_stars", "camera": "punch_in",
                         "narration": "This repo is huge.",
                         "scenes": [{"type": "product", "footage": "hero_stars",
                                     "crop": [0, 30, 540, 900]}]}],
              "repo": "https://github.com/x/y", "meta": {"stars": 1}}
    out = render(script, str(project), config_path=str(tmp_path / "brand_config.json"),
                 captions_path=str(project / "captions.ass"))
    info = _ffprobe(out)
    v = info["streams"][0]
    assert (v["width"], v["height"]) == (1080, 1920)
    assert abs(float(info["format"]["duration"]) - 3.0) < 1.5
