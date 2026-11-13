"""Pillow-generated overlay PNGs for the render (drawn once, composited by FFmpeg).

- browser_frame(): dark browser-chrome with traffic lights + URL pill; repo
  footage sits inside it — instantly reads as "designed", not screen-recorded
- spotlight(): dims the frame, leaves a glowing ring — aims the eye at the
  detail being narrated (region given in 1080x1920 canvas coordinates)
- progress_bar(): thin cyan bar, animated in render.py by cropping width
"""
import math
import os

from PIL import Image, ImageDraw, ImageFilter

CANVAS = (1080, 1920)


def _hex(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def browser_frame(inner_size=(1080, 1620), accent="#0AA1C0"):
    """Rounded browser window PNG sized to CANVAS; transparent outside the
    window. The repo footage is placed under the 'viewport' area in render."""
    W, H = CANVAS
    iw, ih = inner_size
    x0, y0 = (W - iw) // 2, 150
    radius = 46
    bar_h = 92

    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    # drop shadow behind the window
    sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sd = ImageDraw.Draw(sh)
    sd.rounded_rectangle((x0 - 10, y0 - 8, x0 + iw + 10, y0 + ih + 26),
                         radius + 8, fill=(0, 0, 0, 160))
    sh = sh.filter(ImageFilter.GaussianBlur(24))
    img.alpha_composite(sh)

    d = ImageDraw.Draw(img)
    # window body (chrome bar + viewport outline)
    d.rounded_rectangle((x0, y0, x0 + iw, y0 + ih), radius,
                        fill=(22, 24, 27, 255), outline=(58, 62, 66, 255), width=2)
    # chrome bar
    d.rounded_rectangle((x0, y0, x0 + iw, y0 + bar_h), radius,
                        fill=(30, 33, 36, 255))
    d.rectangle((x0, y0 + bar_h - radius, x0 + iw, y0 + bar_h),
                fill=(30, 33, 36, 255))
    # traffic lights
    for i, c in enumerate(((255, 95, 86), (255, 189, 46), (39, 201, 63))):
        cx = x0 + 52 + i * 46
        cy = y0 + bar_h // 2
        d.ellipse((cx - 13, cy - 13, cx + 13, cy + 13), fill=c + (255,))
    # URL pill
    px0, py0 = x0 + 190, y0 + bar_h // 2 - 24
    px1, py1 = x0 + iw - 40, y0 + bar_h // 2 + 24
    d.rounded_rectangle((px0, py0, px1, py1), 24, fill=(44, 48, 52, 255))
    accent_rgb = _hex(accent)
    d.ellipse((px0 + 18, y0 + bar_h // 2 - 8, px0 + 34, y0 + bar_h // 2 + 8),
              outline=accent_rgb + (255,), width=3)
    # separator under the bar
    d.line((x0, y0 + bar_h, x0 + iw, y0 + bar_h), fill=(58, 62, 66, 255), width=2)
    # VIEWPORT HOLE: the footage sits UNDER this PNG in render, so the
    # body area must be transparent — only the bar, border and shadow stay.
    a = img.getchannel("A")
    da = ImageDraw.Draw(a)
    da.rectangle((x0 + 2, y0 + bar_h + 1, x0 + iw - 2, y0 + ih - 2), fill=0)
    img.putalpha(a)
    return img


def viewport_rect(inner_size=(1080, 1620)):
    """Where the repo footage goes inside the frame (render crops into this)."""
    W, _ = CANVAS
    iw, ih = inner_size
    return ((W - iw) // 2, 150 + 92, (W - iw) // 2 + iw, 150 + 92 + (ih - 92))


def spotlight(cx, cy, radius=330, dim=150):
    """Dark vignette with a glowing ring around (cx, cy) on the 1080x1920 canvas."""
    W, H = CANVAS
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rectangle((0, 0, W, H), fill=(0, 0, 0, dim))
    # punch the hole back open
    hole = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    hd = ImageDraw.Draw(hole)
    hd.ellipse((cx - radius, cy - radius, cx + radius, cy + radius),
               fill=(0, 0, 0, dim))
    hole = hole.filter(ImageFilter.GaussianBlur(60))
    img.alpha_composite(Image.composite(Image.new("RGBA", (W, H), (0, 0, 0, 0)),
                                        img, hole.split()[3]))
    # ring
    d = ImageDraw.Draw(img)
    for wdt, alpha in ((16, 90), (8, 200)):
        d.ellipse((cx - radius - wdt // 2, cy - radius - wdt // 2,
                   cx + radius + wdt // 2, cy + radius + wdt // 2),
                  outline=(10, 161, 192, alpha), width=wdt)
    return img


def progress_bar(accent="#0AA1C0", thickness=8):
    """Full-width cyan bar (render.py animates its visible width by time)."""
    W, H = CANVAS
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rectangle((0, 0, W, thickness), fill=_hex(accent) + (255,))
    return img


if __name__ == "__main__":
    out = os.path.join("brand", "assets")
    os.makedirs(out, exist_ok=True)
    browser_frame().save(os.path.join(out, "overlay_chrome.png"))
    spotlight(810, 660).save(os.path.join(out, "overlay_spotlight_stars.png"))
    progress_bar().save(os.path.join(out, "overlay_progress.png"))
    print("overlays written to", out)
