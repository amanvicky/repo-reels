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
