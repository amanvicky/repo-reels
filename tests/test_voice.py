import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from pipeline.voice import build_timeline


def test_build_timeline_orders_beats_and_pauses():
    script = {"beats": [
        {"id": "hook", "narration": "This repo is huge.",
         "pacing": {"rate": "-8%", "pause_after_ms": 350}},
        {"id": "cta", "narration": "Save it now.",
         "pacing": {"rate": "-4%", "pause_after_ms": 0}},
    ]}
    # synthetic per-beat synth results (what synthesize() feeds in)
    synth = {
        "hook": {"duration_ms": 3000, "words": [{"w": "This", "t_ms": 100},
                                                 {"w": "repo", "t_ms": 500}]},
        "cta": {"duration_ms": 1500, "words": [{"w": "Save", "t_ms": 80}]},
    }
    tl = build_timeline(script, synth)
    assert tl["beats"][0]["start_ms"] == 0
    # beat 2 starts after beat1 duration + its pause
    assert tl["beats"][1]["start_ms"] == 3000 + 350
    assert tl["beats"][1]["words"][0]["t_ms"] == 80  # relative to beat start
    assert tl["total_ms"] == 3000 + 350 + 1500
