"""Derive GitGhost upload-ready assets from the original logo.

Outputs (next to the original):
  gitghost_avatar.png      640x640 square, logo centered on brand dark bg
  gitghost_watermark.png   150x150, ghost mark on transparent bg (for video corner)
"""
import os

from PIL import Image, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "gitghost_logo_original.png")

BG = (28, 28, 26)        # #1C1C1A sampled from the logo background
BRAND_CYAN = (12, 175, 218)  # #0CAFDA sampled from the ghost body


def make_avatar():
    logo = Image.open(SRC).convert("RGBA")
    # scale logo to ~86% of canvas width so the circular profile crop
    # never clips the wordmark edges
    W = 640
    target_w = int(W * 0.86)
    ratio = target_w / logo.width
    scaled = logo.resize((target_w, int(logo.height * ratio)), Image.LANCZOS)
    canvas = Image.new("RGBA", (W, W), BG + (255,))
    canvas.alpha_composite(scaled, ((W - scaled.width) // 2, (W - scaled.height) // 2))
    canvas.convert("RGB").save(os.path.join(HERE, "gitghost_avatar.png"))
    print("wrote gitghost_avatar.png (640x640)")


def make_watermark():
    logo = Image.open(SRC).convert("RGBA")
    # cut to the ghost mark (drop the wordmark strip at the bottom)
    ghost = logo.crop((0, 0, logo.width, int(logo.height * 0.84)))
    # knock out the near-black background -> transparency
    px = ghost.load()
    for y in range(ghost.height):
        for x in range(ghost.width):
            r, g, b, a = px[x, y]
            if abs(r - BG[0]) <= 26 and abs(g - BG[1]) <= 26 and abs(b - BG[2]) <= 26:
                px[x, y] = (r, g, b, 0)
    # tighten to content bounds
    bbox = ghost.getbbox()
    ghost = ghost.crop(bbox)
    # pad into a square with soft glow, save at 150x150
    side = max(ghost.size)
    pad = int(side * 0.12)
    sq = Image.new("RGBA", (side + 2 * pad, side + 2 * pad), (0, 0, 0, 0))
    glow = Image.new("RGBA", sq.size, (0, 0, 0, 0))
    mark_pos = (pad, pad)
    tmp = Image.new("RGBA", sq.size, (0, 0, 0, 0))
    tmp.alpha_composite(ghost, mark_pos)
    alpha = tmp.split()[3].filter(ImageFilter.GaussianBlur(6))
    glow.putalpha(alpha.point(lambda v: int(v * 0.55)))
    glow_tint = Image.new("RGBA", sq.size, BRAND_CYAN + (0,))
    glow_tint.putalpha(glow.split()[3])
    sq.alpha_composite(glow_tint)
    sq.alpha_composite(tmp)
    sq.resize((150, 150), Image.LANCZOS).save(os.path.join(HERE, "gitghost_watermark.png"))
    print("wrote gitghost_watermark.png (150x150, transparent)")


if __name__ == "__main__":
    make_avatar()
    make_watermark()
