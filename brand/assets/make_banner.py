"""GitGhost channel banner — 2048x1152, YouTube-safe layout.

Layout: ghost mark (knocked out of the original logo) + wordmark + tagline,
rendered as one group and auto-scaled to fit the mobile-safe center zone
(1546x423) so nothing critical is cropped on any device. Faint circuit
traces + soft cyan glow fill the full canvas.
"""
import os
import random

from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "gitghost_logo_original.png")

W, H = 2048, 1152
SAFE_W, SAFE_H = 1546, 423
BG = (28, 28, 26)          # #1C1C1A
CYAN = (12, 175, 218)      # #0CAFDA
TEAL = (45, 212, 191)      # secondary trace color from the logo
WHITE = (245, 247, 246)

random.seed(11)


def load_ghost():
    """Ghost mark via cyan-pixel detection (v2 logo: outline ghost + wordmark
    on #323232 — bbox of cyan pixels excludes the wordmark and artifacts)."""
    img = Image.open(SRC).convert("RGB")
    w, h = img.size
    px = img.load()
    xs, ys = [], []
    for y in range(0, h, 2):
        for x in range(0, w, 2):
            r, g, b = px[x, y]
            if b > r + 40 and g > r + 20 and b > 90:
                xs.append(x)
                ys.append(y)
    if not xs:
        raise RuntimeError("no cyan ghost pixels found in source")
    pad = int(min(w, h) * 0.02)
    ghost = img.crop((max(0, min(xs) - pad), max(0, min(ys) - pad),
                      min(w, max(xs) + pad), min(h, max(ys) + pad))).convert("RGBA")
    bg = img.getpixel((5, 5))
    gp = ghost.load()
    for y in range(ghost.height):
        for x in range(ghost.width):
            r, g, b, a = gp[x, y]
            if abs(r - bg[0]) <= 30 and abs(g - bg[1]) <= 30 and abs(b - bg[2]) <= 30:
                gp[x, y] = (r, g, b, 0)
    return ghost.crop(ghost.getbbox())


def font(size):
    for name in ("SegUIBlk.ttf", "ariblk.ttf", "segoeuib.ttf", "arialbd.ttf"):
        p = os.path.join(r"C:\Windows\Fonts", name)
        if os.path.exists(p):
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


def circuit_traces(base):
    """Faint PCB-style traces wandering across the dark canvas."""
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    for _ in range(26):
        x, y = random.randint(0, W), random.randint(0, H)
        pts = [(x, y)]
        for _ in range(random.randint(3, 6)):
            # orthogonal-ish PCB routing
            dx = random.choice([-1, 1]) * random.randint(90, 340)
            dy = random.choice([-1, 0, 1]) * random.randint(0, 220)
            x, y = max(0, min(W - 1, x + dx)), max(0, min(H - 1, y + dy))
            pts.append((x, y))
        color = (CYAN if random.random() < 0.6 else TEAL) + (random.randint(26, 60),)
        d.line(pts, fill=color, width=random.choice([3, 4, 5]), joint="curve")
        for px_, py_ in (pts[0], pts[-1]):
            r = random.randint(9, 16)
            d.ellipse((px_ - r, py_ - r, px_ + r, py_ + r), fill=color)
    return Image.alpha_composite(base, layer)


def main():
    img = Image.new("RGB", (W, H), BG)

    # soft cyan ambience behind the safe area
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    cx, cy = W // 2, H // 2
    gd.ellipse((cx - 700, cy - 330, cx + 700, cy + 330), fill=CYAN + (34,))
    glow = glow.filter(ImageFilter.GaussianBlur(180))
    img = Image.alpha_composite(img.convert("RGBA"), glow)

    img = circuit_traces(img)

    # ---- content group (ghost + text) on its own canvas, ----
    # ---- then auto-scaled to fit the mobile-safe zone    ----
    ghost = load_ghost()
    gh = 380
    gw = int(ghost.width * gh / ghost.height)
    ghost = ghost.resize((gw, gh), Image.LANCZOS)

    f_word = font(150)
    f_tag = font(46)
    word_white = "THE GIT "
    word_cyan = "GHOST"
    tagline = "The ghost that finds the best GitHub repos"

    probe = ImageDraw.Draw(Image.new("RGBA", (10, 10)))
    w1 = probe.textlength(word_white, font=f_word)
    w2 = probe.textlength(word_cyan, font=f_word)
    tag_w = probe.textlength(tagline, font=f_tag)
    tag_h = 70  # tagline strip below the wordmark
    gap = 90
    group_w = int(gw + gap + max(w1 + w2, tag_w))
    group_h = gh + tag_h
    group = Image.new("RGBA", (group_w, group_h), (0, 0, 0, 0))
    gd = ImageDraw.Draw(group)
    group.alpha_composite(ghost, (0, 0))
    ty = gh // 2 - 95
    gd.text((gw + gap, ty), word_white, font=f_word, fill=WHITE + (255,))
    gd.text((gw + gap + w1, ty), word_cyan, font=f_word, fill=CYAN + (255,))
    gd.text((gw + gap, ty + 190), tagline, font=f_tag, fill=(200, 205, 204, 235))

    scale = min(1.0, (SAFE_W - 60) / group_w)
    if scale < 1.0:
        group = group.resize((int(group_w * scale), int(group_h * scale)), Image.LANCZOS)
    gx = (W - group.width) // 2
    gy = (H - group.height) // 2

    # drop shadow under the scaled group for depth
    sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sh.alpha_composite(group, (gx + 6, gy + 10))
    alpha = sh.split()[3].filter(ImageFilter.GaussianBlur(10))
    shadow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    shadow.putalpha(alpha)
    img = Image.alpha_composite(img, shadow)

    final = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    final.alpha_composite(group, (gx, gy))
    img = Image.alpha_composite(img, final)
    img.convert("RGB").save(os.path.join(HERE, "gitghost_banner.png"), quality=95)
    print("wrote gitghost_banner.png (2048x1152), group scale %.2f" % scale)


if __name__ == "__main__":
    main()
