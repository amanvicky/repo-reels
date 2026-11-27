"""Outro card: brand bg, ghost watermark, channel name, CTA, sign-off."""
import os

from PIL import Image, ImageDraw, ImageFont


def _font(path, size):
    if path and os.path.exists(path):
        return ImageFont.truetype(path, size)
    for n in ("C:/Windows/Fonts/ariblk.ttf", "C:/Windows/Fonts/arialbd.ttf"):
        if os.path.exists(n):
            return ImageFont.truetype(n, size)
    return ImageFont.load_default()


def _fit_font(draw, text, path, size, max_w=980):
    """Shrink until the single line fits max_w (PIL never auto-fits)."""
    while size > 14 and draw.textlength(text, font=_font(path, size)) > max_w:
        size -= 2
    return _font(path, size)


def make_outro(config, out_path, size=(1080, 1920)):
    W, H = size
    bg = tuple(int(config["bg"].lstrip("#")[i:i+2], 16) for i in (0, 2, 4))
    accent = tuple(int(config["accent"].lstrip("#")[i:i+2], 16) for i in (0, 2, 4))
    img = Image.new("RGB", (W, H), bg)
    d = ImageDraw.Draw(img)
    # ghost mark, big, centered upper half
    wm = config.get("watermark_path")
    if wm and os.path.exists(wm):
        mark = Image.open(wm).convert("RGBA")
        side = int(W * 0.62)
        mark = mark.resize((side, side), Image.LANCZOS)
        img.paste(mark, ((W - side) // 2, int(H * 0.24)), mark)
    f_name = _fit_font(d, config.get("channel_name", "GitGhost"),
                       config.get("font_path"), 110)
    # CTA must keep real side margins on the phone (was grazing the corners)
    f_cta = _fit_font(d, config.get("outro_cta", ""),
                      config.get("font_path"), 52, max_w=900)
    f_sign = _fit_font(d, config.get("signoff", ""),
                       config.get("font_path"), 36)
    name = config.get("channel_name", "GitGhost")
    w = d.textlength(name, font=f_name)
    d.text(((W - w) / 2, H * 0.55), name, font=f_name, fill=accent)
    cta = config.get("outro_cta", "")
    w = d.textlength(cta, font=f_cta)
    d.text(((W - w) / 2, H * 0.66), cta, font=f_cta, fill=(235, 235, 235))
    sign = config.get("signoff", "")
    w = d.textlength(sign, font=f_sign)
    d.text(((W - w) / 2, H * 0.73), sign, font=f_sign, fill=(196, 204, 212))
    img.save(out_path, quality=95)
    return out_path
