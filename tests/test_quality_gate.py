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
