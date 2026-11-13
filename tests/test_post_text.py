import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from pipeline.post_text import write_post_text

SCRIPT = {
    "repo": "https://github.com/owner/name",
    "meta": {"stars": 47200, "language": "Python", "topic": "ai-agents"},
    "beats": [{"id": "hook", "narration": "Forty-seven thousand devs use this.",
               "footage": "hero_stars", "camera": "punch_in"}],
    "cta_text": "Follow for one killer repo every day",
}
CFG = {"channel_name": "GitGhost", "handle": "@the.gitghost",
       "yt_handle": "@thegitghost", "signoff": "another find from the ghost"}


def test_post_text_limits_and_links(tmp_path):
    out = write_post_text(SCRIPT, CFG, str(tmp_path))
    md = open(out, encoding="utf-8").read()
    assert "owner/name" in md and "47.2k" in md
    yt_title = md.split("YT_TITLE:")[1].split("\n")[0].strip()
    assert len(yt_title) <= 100
    ig = md.split("IG_CAPTION:")[1]
    assert len(ig) <= 2200
    assert md.count("#") >= 3
    assert "@thegitghost" in md and "@the.gitghost" in md
