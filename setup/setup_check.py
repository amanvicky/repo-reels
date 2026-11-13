"""One-shot environment verification: prints exact fixes for what's missing."""
import shutil
import subprocess
import sys


def main() -> int:
    ok = True
    v = sys.version_info
    if v < (3, 10):
        print("MISSING: Python >= 3.10 (you have %d.%d)" % (v.major, v.minor)); ok = False
    if shutil.which("ffmpeg") is None:
        print("MISSING: ffmpeg  ->  winget install Gyan.FFmpeg  (then reopen terminal)")
        ok = False
    else:
        print("ok: ffmpeg", subprocess.run(["ffmpeg", "-version"], capture_output=True, text=True).stdout.splitlines()[0][:60])
    try:
        import playwright  # noqa
        print("ok: playwright")
    except ImportError:
        print("MISSING: playwright  ->  pip install playwright && playwright install chromium"); ok = False
    try:
        import edge_tts  # noqa
        print("ok: edge-tts")
    except ImportError:
        print("MISSING: edge-tts  ->  pip install edge-tts"); ok = False
    try:
        import PIL  # noqa
        print("ok: Pillow")
    except ImportError:
        print("MISSING: Pillow  ->  pip install Pillow"); ok = False
    import os
    font = r"C:\Windows\Fonts\SegUIBlk.ttf"
    if not os.path.exists(font):
        print("WARN: Segoe UI Black not found at", font, "- render.py will fall back to Arial Black")
    print("ALL GOOD" if ok else "FIX THE ITEMS ABOVE")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
