"""Record the REAL repo with Playwright — one webm clip per footage type.

Offline safe: callers may route()-mock github.com (tests do).
Fallback (spec §10): page fails to load -> PNG screenshots for Ken Burns in render.
"""
import json
import os
import time

from playwright.sync_api import sync_playwright

VIEWPORT = {"width": 1080, "height": 1920}
DURATIONS = {"hero_stars": 6, "readme_scroll": 13, "code_zoom": 13, "proof_demo": 9}


def _wait(page, ms):
    page.wait_for_timeout(ms)


def _prime(page):
    """Sweep the page once so lazy sidebar sections mount and FILL — GitHub
    renders them as skeleton bars when they first scroll into view, and the
    bars populate only after a round trip. Sweep bottom, settle, back to top
    so the recorded motion starts on a fully populated page."""
    height = page.evaluate("document.body.scrollHeight")
    for i in range(1, 7):
        page.evaluate("window.scrollTo(0, %d)" % int(height * i / 6))
        page.wait_for_timeout(350)
    page.evaluate("window.scrollTo(0, 0)")
    page.wait_for_timeout(1500)


def _record(page, url, seconds, motion):
    """Drive the page for `seconds` while the context records.

    Returns (webm path, trim seconds): the recording starts at page creation,
    so everything before the primed, settled page (navigation, load tail,
    priming sweep) must be skipped by the renderer."""
    page.goto(url, wait_until="domcontentloaded", timeout=30000)
    # settle: images/fonts/layout finish before any motion
    page.wait_for_load_state("load", timeout=15000)
    page.wait_for_timeout(800)
    _prime(page)
    trim_s = page.evaluate("performance.now()") / 1000.0 + 0.5
    deadline = time.time() + seconds
    while time.time() < deadline:
        motion(page)
    video = page.video
    page.close()  # finalize this page's recording; context stays open for other clips
    return video.path(), trim_s


def record_clips(page, script, project_dir):
    """Record one clip per distinct footage type used by the script."""
    os.makedirs(os.path.join(project_dir, "footage"), exist_ok=True)
    needed = []
    for b in script["beats"]:
        f = b["footage"]
        if f not in needed and f != "outro":
            needed.append(f)
    url = script["repo"]
    out = {}
    trims = {}
    motions = {
        # hero holds the About sidebar (star counter) — no wheel: any scroll
        # drifts the rows under the fixed crop edges mid-scene; the push-in
        # carries the motion instead.
        "hero_stars": lambda p: _wait(p, 700),
        "readme_scroll": lambda p: (_wait(p, 500), p.mouse.wheel(0, 260)),
        "code_zoom": lambda p: (_wait(p, 900), p.mouse.wheel(0, 140)),
        "proof_demo": lambda p: (_wait(p, 600), p.mouse.wheel(0, 180)),
    }
    for name in needed:
        # fresh page per clip so each webm covers exactly one motion script
        page2 = page.context.new_page()
        try:
            raw, trim_s = _record(page2, url, DURATIONS.get(name, 8), motions[name])
            dest = os.path.abspath(os.path.join(project_dir, "footage", name + ".webm"))
            os.replace(raw, dest)
            out[name] = dest
            trims[name] = round(trim_s, 2)
        except Exception as e:
            print("capture fallback (screenshots) for %s: %s" % (name, e))
            out[name] = _screenshot_fallback(page2, url, name, project_dir)
        finally:
            page2.close()
    meta = {"clips": out, "trim_s": trims, "viewport": VIEWPORT}
    with open(os.path.join(project_dir, "footage", "capture_meta.json"), "w") as f:
        json.dump(meta, f, indent=2)
    return out


def _screenshot_fallback(page, url, name, project_dir):
    """Spec §10: unreachable page -> screenshots; render.py Ken-Burns them."""
    d = os.path.abspath(os.path.join(project_dir, "footage", name + "_shots"))
    os.makedirs(d, exist_ok=True)
    try:
        page.goto(url, wait_until="domcontentloaded", timeout=20000)
    except Exception:
        pass
    for i in range(4):
        page.screenshot(path=os.path.join(d, "shot_%d.png" % i))
        page.mouse.wheel(0, 400)
        page.wait_for_timeout(300)
    with open(os.path.join(d, "FALLBACK"), "w") as f:
        f.write("ken_burns")
    return d


def capture_all(script, project_dir):
    with sync_playwright() as p:
        browser = p.chromium.launch()
        # colorScheme at CONTEXT level: every page paints dark from first frame
        # (GitHub honors prefers-color-scheme when logged out).
        ctx = browser.new_context(viewport=VIEWPORT,
                                  color_scheme="dark",
                                  record_video_size={"width": 1080, "height": 1920},
                                  record_video_dir=os.path.join(project_dir, "footage"),
                                  user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64)")
        page = ctx.new_page()
        paths = record_clips(page, script, project_dir)
        # note: record_clips closes per-clip pages; closing ctx flushes the spare
        ctx.close()
        browser.close()
    return paths


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--project", required=True)
    a = ap.parse_args()
    script = json.load(open(os.path.join(a.project, "script.json"), encoding="utf-8"))
    print(json.dumps(capture_all(script, a.project), indent=2))
