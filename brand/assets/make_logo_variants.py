"""GitGhost v2 logo derivatives.

Source: gitghost_logo_original.png (1408x768, ghost outline + wordmark on
#323232). The ghost is located by cyan-pixel detection (excludes the white
wordmark and any corner artifacts), then:
  gitghost_avatar.png      640x640 ghost-only on brand dark bg
  gitghost_watermark.png   150x150 ghost-only, transparent bg + cyan glow
"""
import os

from PIL import Image, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "gitghost_logo_original.png")

BRAND_BG = (28, 28, 26)       # #1C1C1A canvas for the avatar
CYAN = (41, 163, 196)         # v2 outline cyan (fallback; re-sampled below)


def load_ghost():
    """Return the ghost mark (RGBA, transparent bg) + the sampled cyan."""
    img = Image.open(SRC).convert("RGB")
    w, h = img.size
    px = img.load()
    # collect cyan-ish pixels: blue and green clearly above red
    cyan_px = []
    for y in range(0, h, 2):
        for x in range(0, w, 2):
            r, g, b = px[x, y]
            if b > r + 40 and g > r + 20 and b > 90:
                cyan_px.append((x, y, (r, g, b)))
    if not cyan_px:
        raise RuntimeError("no cyan ghost pixels found in source")
    xs = [p[0] for p in cyan_px]
    ys = [p[1] for p in cyan_px]
    pad = int(min(w, h) * 0.02)
    box = (max(0, min(xs) - pad), max(0, min(ys) - pad),
           min(w, max(xs) + pad), min(h, max(ys) + pad))
    # brightest saturated cyan inside the bbox = true accent
    best, best_score = CYAN, -1
    for x, y, (r, g, b) in cyan_px:
        score = g + b - 2 * r
        if score > best_score:
            best_score, best = score, (r, g, b)
    ghost = img.crop(box).convert("RGBA")
    # knock out the dark background -> transparency
    bg = img.getpixel((5, 5))
    gp = ghost.load()
    for y in range(ghost.height):
        for x in range(ghost.width):
            r, g, b, a = gp[x, y]
            if abs(r - bg[0]) <= 30 and abs(g - bg[1]) <= 30 and abs(b - bg[2]) <= 30:
                gp[x, y] = (r, g, b, 0)
    return ghost.crop(ghost.getbbox()), best


def make_avatar(ghost):
    side = 640
    target = int(side * 0.78)          # ghost fills ~78% -> safe in circle crop
    ratio = target / max(ghost.size)
    mark = ghost.resize((target, int(ghost.height * ratio)), Image.LANCZOS)
    canvas = Image.new("RGBA", (side, side), BRAND_BG + (255,))
    canvas.alpha_composite(mark, ((side - mark.width) // 2,
                                  (side - mark.height) // 2))
    canvas.convert("RGB").save(os.path.join(HERE, "gitghost_avatar.png"))
    print("wrote gitghost_avatar.png (640x640, ghost-only)")


def make_watermark(ghost, cyan):
    side = max(ghost.size)
    pad = int(side * 0.12)
    sq = Image.new("RGBA", (side + 2 * pad, side + 2 * pad), (0, 0, 0, 0))
    tmp = Image.new("RGBA", sq.size, (0, 0, 0, 0))
    tmp.alpha_composite(ghost, (pad, pad))
    glow = Image.new("RGBA", sq.size, (0, 0, 0, 0))
    alpha = tmp.split()[3].filter(ImageFilter.GaussianBlur(6))
    glow.putalpha(alpha.point(lambda v: int(v * 0.55)))
    tint = Image.new("RGBA", sq.size, cyan + (0,))
    tint.putalpha(glow.split()[3])
    sq.alpha_composite(tint)
    sq.alpha_composite(tmp)
    sq.resize((150, 150), Image.LANCZOS).save(
        os.path.join(HERE, "gitghost_watermark.png"))
    print("wrote gitghost_watermark.png (150x150, transparent)")


if __name__ == "__main__":
    g, accent = load_ghost()
    print("accent sampled: #%02X%02X%02X" % accent)
    make_avatar(g)
    make_watermark(g, accent)
