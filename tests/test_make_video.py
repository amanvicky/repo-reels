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
