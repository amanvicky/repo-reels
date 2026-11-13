"""Scene engine — Pillow frame sequences -> mp4 via ffmpeg image2pipe.

Three scene types (the visual grammar of the reel):
  text_scenes    - kinetic typography: words slide/blur in one by one over a
                   drifting dark gradient (the story carrier)
  stat_scene     - giant count-up number (proof moment)
  product_scene  - tight full-bleed crop of the repo capture with a slow push
                   (the receipts; FFmpeg side, not Pillow)

All scene builders return ffmpeg commands (no temp PNG folders): Pillow draws
frames straight into the encoder via image2pipe. Deterministic output.
"""
import io
import math
import os
import subprocess

from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H, FPS = 1080, 1920, 30
BG_TOP = (16, 21, 26)
BG_BOT = (24, 27, 30)


def _font(size):
    for name in ("C:/Windows/Fonts/ariblk.ttf", "C:/Windows/Fonts/segoeuib.ttf",
                 "C:/Windows/Fonts/arialbd.ttf"):
        if os.path.exists(name):
            return ImageFont.truetype(name, size)
    return ImageFont.load_default()


def _ease_out(t):
    return 1 - (1 - t) ** 3


def _bg(t01, accent=(10, 161, 192)):
    """Dark vertical gradient + faint drifting grid + corner glow."""
    img = Image.new("RGB", (W, H))
    px = img.load()
    for y in range(H):
        f = y / H
        px_row = tuple(int(BG_TOP[i] + (BG_BOT[i] - BG_TOP[i]) * f) for i in range(3))
        for x in range(W):
            px[x, y] = px_row
    d = ImageDraw.Draw(img, "RGBA")
    # drifting dot grid
    off = int(t01 * 60) % 90
    for gy in range(-90, H + 90, 90):
        for gx in range(-90, W + 90, 90):
            d.ellipse((gx + off - 2, gy + off // 2 - 2, gx + off + 2, gy + off // 2 + 2),
                      fill=(255, 255, 255, 10))
    # slow-moving accent glow
    gx = int(W * (0.3 + 0.4 * math.sin(t01 * math.pi)))
    gy = int(H * 0.35)
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.ellipse((gx - 520, gy - 520, gx + 520, gy + 520), fill=accent + (26,))
    glow = glow.filter(ImageFilter.GaussianBlur(160))
    img = Image.alpha_composite(img.convert("RGBA"), glow).convert("RGB")
    return img


def _pipe_frames(frames, out_path, dur_s):
    """Encode an iterator of RGB PIL frames straight into an mp4."""
    cmd = ["ffmpeg", "-y", "-v", "error",
           "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "%dx%d" % (W, H),
           "-r", str(FPS), "-i", "-",
           "-t", "%.2f" % dur_s, "-r", str(FPS),
           "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "fast",
           "-crf", "19", out_path]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE,
                            stderr=subprocess.PIPE)
    for fr in frames:
        proc.stdin.write(fr.tobytes())
    proc.stdin.close()
    err = proc.stderr.read().decode("utf-8", "replace")
    if proc.wait() != 0:
        raise RuntimeError("scene encode failed: " + err[-1200:])


def _fit_layout(words, max_w=980):
    """Fit words on 1-2 centered lines: shrink, then wrap. Returns
    (line_index_groups, font_size, widths)."""
    d = ImageDraw.Draw(Image.new("RGB", (8, 8)))
    size = 150
    while True:
        f = _font(size)
        widths = [d.textlength(w["t"], font=f) for w in words]
        space = d.textlength(" ", font=f)
        total = sum(widths) + space * (len(words) - 1)
        if total <= max_w:
            return [list(range(len(words)))], size, widths
        if size > 92:
            size -= 12
            continue
        best = None
        for cut in range(1, len(words)):
            l1 = sum(widths[:cut]) + space * (cut - 1)
            l2 = sum(widths[cut:]) + space * (len(words) - cut - 1)
            if l1 <= max_w and l2 <= max_w:
                score = abs(l1 - l2)
                if best is None or score < best[0]:
                    best = (score, cut)
        if best:
            return [list(range(best[1])), list(range(best[1], len(words)))], \
                size, widths
        size -= 8
        if size < 44:
            return [list(range(len(words)))], 44, widths


def _draw_words(img, model, layout, accent, cy=880):
    """Draw fitted lines; each word pops (scale+lift) per its progress."""
    d = ImageDraw.Draw(img)
    groups, size, widths = layout
    space = d.textlength(" ", font=_font(size))
    line_h = int(size * 1.22)
    y0 = cy - line_h * (len(groups) - 1) / 2
    for li, group in enumerate(groups):
        line_w = sum(widths[i] for i in group) + space * (len(group) - 1)
        x = (W - line_w) / 2
        for i in group:
            w = model[i]
            tw = widths[i]
            e = _ease_out(min(1.0, w["pop"]))
            lift = int(46 * (1 - e))
            scale = 0.82 + 0.18 * e
            wf = _font(int(size * scale))
            color = accent if w.get("accent") else (245, 247, 246)
            wx = x - tw * (scale - 1) / 2
            wy = y0 + li * line_h + lift
            d.text((wx - 4, wy + 7), w["t"], font=wf, fill=(0, 0, 0), anchor="la")
            d.text((wx, wy), w["t"], font=wf, fill=color, anchor="la")
            x += tw + space
    return img


def text_scene(out_path, dur_s, phrases, accent=(10, 161, 192)):
    """Kinetic typography. phrases: list of dicts
    {"text": str, "start": s, "accent": bool} — one line per phrase.
    Words of a phrase pop in across its first 0.9s; phrase swaps are hard cuts.
    """
    total_frames = int(dur_s * FPS)

    def frames():
        for n in range(total_frames):
            t = n / FPS
            img = _bg(t / max(dur_s, 0.01))
            # current phrase = last one whose start <= t
            cur = None
            for p in phrases:
                if t >= p["start"]:
                    cur = p
            words = cur["text"].split()
            age = t - cur["start"]
            model = []
            for i, wd in enumerate(words):
                pop_start = i * 0.22
                pop = max(0.0, min(1.0, (age - pop_start) / 0.30))
                model.append({"t": wd, "pop": pop,
                              "accent": cur.get("accent") and i == len(words) - 1})
            layout = _fit_layout(model)
            _draw_words(img, model, layout, accent)
            yield img
    _pipe_frames(frames(), out_path, dur_s)


def stat_scene(out_path, dur_s, number, label, accent=(10, 161, 192)):
    """Giant count-up number + label. Both left-anchored at computed x
    (anchor='ma' here shifted everything left by half its width)."""
    total_frames = int(dur_s * FPS)

    def fmt(v):
        return "{:,}".format(int(v))

    def frames():
        for n in range(total_frames):
            t = n / FPS
            img = _bg(t / max(dur_s, 0.01))
            d = ImageDraw.Draw(img)
            f_label = _font(80)
            f_num_full = _font(300)
            label_u = label.upper()
            lw = d.textlength(label_u, font=f_label)
            d.text(((W - lw) / 2, 640), label_u, font=f_label,
                   fill=(170, 178, 176), anchor="la",
                   stroke_width=2, stroke_fill=(0, 0, 0))
            grow = _ease_out(min(1.0, t / (dur_s * 0.55)))
            val = number * grow
            num = fmt(val)
            # auto-fit: shrink so the FINAL number + star always fit the frame
            # (stroke_width adds ~10px; keep a 60px margin)
            f_num = f_num_full
            fs = 300
            star_r = int(fs * 0.62)
            final_w = d.textlength(fmt(number), font=f_num_full) + star_r * 2 + 50
            while final_w > 1000 and fs > 120:
                fs -= 20
                f_num = _font(fs)
                star_r = int(fs * 0.62)
                final_w = d.textlength(fmt(number), font=f_num) + star_r * 2 + 50
            nw = d.textlength(num, font=f_num)
            sw = star_r * 2 + 50 if grow >= 0.999 else 0
            x0 = (W - nw - sw) / 2
            color = accent if grow >= 0.999 else (245, 247, 246)
            d.text((x0, 810), num, font=f_num, fill=color, anchor="la",
                   stroke_width=5, stroke_fill=(0, 0, 0))
            if grow >= 0.999:
                scx, scy = x0 + nw + 20 + star_r, 810 + int(fs * 0.52)
                pts = []
                for k in range(10):
                    ang = -math.pi / 2 + k * math.pi / 5
                    rr = star_r if k % 2 == 0 else star_r * 0.42
                    pts.append((scx + rr * math.cos(ang), scy + rr * math.sin(ang)))
                d.polygon(pts, fill=accent)
            yield img
    _pipe_frames(frames(), out_path, dur_s)


def product_scene(out_path, footage, crop, dur_s, camera="push", push=1.12):
    """Full-bleed tight crop of the capture with a slow push-in (FFmpeg side).

    crop: (x, y, w, h) in capture coordinates (1080x1920 page space).
    push: max zoom of the push-in — set higher (e.g. 1.5) to land tight on a
    detail like a star counter.
    """
    cx, cy, cw, ch = crop
    frames = max(1, int(dur_s * FPS))
    if camera == "push":
        z = "min(1+%0.2f*on/%d,%0.2f)" % (push - 1, frames, push)
    else:
        z = "%0.2f" % (1 + (push - 1) * 0.4)
    vf = ("crop=%d:%d:%d:%d,fps=%d,"
          "zoompan=z='%s':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=1:"
          "s=%dx%d:fps=%d,"
          "eq=contrast=1.06:saturation=1.14,format=yuv420p"
          % (cw, ch, cx, cy, FPS, z, W, H, FPS))
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", "1.2", "-i", footage,
                    "-vf", vf, "-t", "%.2f" % dur_s, "-r", str(FPS), "-an",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "fast",
                    out_path], check=True,
                   capture_output=True, text=True)
