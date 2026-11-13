import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

# taller than the 1080x1920 viewport with alternating backgrounds, so the scroll
# motions actually change pixels on screen and the screencast encodes real frames
# (plan's 4x300px page fit wholly in the viewport -> clips recorded ~2KB, under
# the >10KB assertion)
FAKE_REPO = """
<html><head><title>fake</title></head><body style="margin:0">
<div id="repo-stars-counter-star" style="font-size:60px;padding:40px">47.2k</div>
""" + "".join(
    '<div style="height:420px;background:%s;padding:30px;font-size:34px">'
    "README section %d</div>" % ("#21262d" if i % 2 else "#161b22", i)
    for i in range(1, 13)
) + """
</body></html>
"""


def test_capture_all_writes_clips(tmp_path):
    from playwright.sync_api import sync_playwright
    from pipeline import capture

    script = {"repo": "https://github.com/fake/repo",
              "beats": [{"id": "hook", "footage": "hero_stars"},
                        {"id": "intro", "footage": "readme_scroll"}]}

    with sync_playwright() as p:
        browser = p.chromium.launch()
        ctx = browser.new_context(viewport={"width": 1080, "height": 1920},
                                  record_video_dir=str(tmp_path),
                                  record_video_size={"width": 1080, "height": 1920})
        page = ctx.new_page()
        # ctx-scoped route: record_clips() navigates fresh pages, so a page-scoped
        # route would let them hit real github.com (breaks the offline rule)
        ctx.route("https://github.com/fake/repo",
                  lambda route: route.fulfill(body=FAKE_REPO, content_type="text/html"))
        paths = capture.record_clips(page, script, project_dir=str(tmp_path))
        ctx.close(); browser.close()

    assert set(paths) == {"hero_stars", "readme_scroll"}
    for name, rel in paths.items():
        assert os.path.exists(rel) and os.path.getsize(rel) > 10_000
