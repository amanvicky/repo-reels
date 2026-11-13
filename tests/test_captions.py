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
    assert "&H00DAAF0C" in content.upper().replace(" ", "")
    assert "PlayResX:1080" in content.replace(" ", "") and "PlayResY:1920" in content.replace(" ", "")
