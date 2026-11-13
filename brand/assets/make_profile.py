"""GitGhost profile picture generator.

Draws the ghost mascot at 2000x2000 (supersampled), exports 1000x1000
uploads plus a 60px legibility strip. Variants:
  a_spectral - spectral-green ghost, dark eyes, terminal-cursor mouth
  b_classic  - ghost-white body, green cursor mouth (max contrast)
  c_terminal - green outline ghost, line-art terminal look
"""
import math
import os

from PIL import Image, ImageDraw, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))

# Brand palette (spec section 16)
BG = (13, 17, 23, 255)        # GitHub dark #0D1117
ACCENT = (57, 255, 176, 255)  # spectral green #39FFB0
WHITE = (244, 249, 246, 255)  # ghost white

S = 2000  # working canvas


def arc_points(cx, cy, r, a0, a1, step=4):
    pts = []
    n = max(2, int(abs(a1 - a0) / step))
    for i in range(n + 1):
        a = math.radians(a0 + (a1 - a0) * i / n)
        pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return pts


def body_polygon():
    """Dome top, straight sides, three hem lobes (classic sheet ghost)."""
    pts = [(550, 1500)]                       # bottom-left
    pts.append((550, 850))                    # up the left side
    pts += arc_points(1000, 850, 450, 180, 360)  # dome
    pts.append((1450, 1500))                  # down the right side
    for cx in (1300, 1000, 700):              # hem lobes, right to left
        pts += arc_points(cx, 1500, 150, 0, 180)
    return pts


EYES = [(775, 895, 925, 1105), (1075, 895, 1225, 1105)]  # two vertical ellipses
MOUTH = (915, 1268, 1085, 1312)  # terminal cursor "_"


def base_canvas():
    img = Image.new("RGBA", (S, S), BG)
    # ambient glow behind the ghost
    glow = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    g = ImageDraw.Draw(glow)
    g.ellipse((300, 250, 1700, 1650), fill=(57, 255, 176, 60))
    glow = glow.filter(ImageFilter.GaussianBlur(260))
    img = Image.alpha_composite(img, glow)
    return img


def ghost_glow(img):
    """Soft accent halo hugging the body silhouette."""
    layer = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    d.polygon(body_polygon(), fill=(57, 255, 176, 160))
    layer = layer.filter(ImageFilter.GaussianBlur(70))
    return Image.alpha_composite(img, layer)


def variant_spectral():
    img = ghost_glow(base_canvas())
    d = ImageDraw.Draw(img)
    d.polygon(body_polygon(), fill=ACCENT)
    for e in EYES:
        d.ellipse(e, fill=BG)
    d.rounded_rectangle(MOUTH, radius=18, fill=BG)
    return img, "a_spectral"


def variant_classic():
    img = ghost_glow(base_canvas())
    d = ImageDraw.Draw(img)
    d.polygon(body_polygon(), fill=WHITE)
    for e in EYES:
        d.ellipse(e, fill=BG)
    d.rounded_rectangle(MOUTH, radius=18, fill=ACCENT)  # green cursor mouth
    return img, "b_classic"


def variant_terminal():
    img = base_canvas()
    layer = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    pts = body_polygon()
    d.line(pts + [pts[0]], fill=ACCENT, width=44, joint="curve")
    for e in EYES:
        d.ellipse(e, fill=ACCENT)
    d.rounded_rectangle(MOUTH, radius=18, fill=ACCENT)
    halo = layer.filter(ImageFilter.GaussianBlur(40))
    img = Image.alpha_composite(img, halo)
    return Image.alpha_composite(img, layer), "c_terminal"


def main():
    renders = [variant_spectral(), variant_classic(), variant_terminal()]
    strip = []
    for img, name in renders:
        out = img.resize((1000, 1000), Image.LANCZOS).convert("RGB")
        out.save(os.path.join(HERE, f"profile_{name}.png"))
        strip.append(out.resize((60, 60), Image.LANCZOS))
        print("wrote profile_%s.png" % name)
    sheet = Image.new("RGB", (60 * len(strip) + 8 * (len(strip) + 1), 76), BG[:3])
    for i, t in enumerate(strip):
        sheet.paste(t, (8 + i * 68, 8))
    sheet.save(os.path.join(HERE, "strip_60px.png"))
    print("wrote strip_60px.png")


if __name__ == "__main__":
    main()
