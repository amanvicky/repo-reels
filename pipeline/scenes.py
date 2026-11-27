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


_NOISE = None


def _noise_rgb():
    """Deterministic monochrome noise layer — 2.5% blend into the gradient
    kills the banding that dark radial glows show on flat phone screens."""
    global _NOISE
    if _NOISE is None:
        import random
        rng = random.Random(7)
        tile = Image.new("L", (512, 512))
        tile.putdata([rng.randint(0, 255) for _ in range(512 * 512)])
        _NOISE = tile.resize((W, H), Image.NEAREST).convert("RGB")
    return _NOISE


def _bg(t01, accent=(10, 161, 192)):
    """Dark vertical gradient + faint drifting grid + corner glow."""
    img = Image.new("RGB", (W, H))
    px = img.load()
    for y in range(H):
        f = y / H
        px_row = tuple(int(BG_TOP[i] + (BG_BOT[i] - BG_TOP[i]) * f) for i in range(3))
        for x in range(W):
            px[x, y] = px_row
    img = Image.blend(img, _noise_rgb(), 0.025)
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


def logo_scene(out_path, dur_s, config, accent=(10, 161, 192)):
    """Brand logo card: ghost mark scales/fades in over the dark gradient,
    channel name + accent underline follow. The channel's title card."""
    total_frames = int(dur_s * FPS)
    name = config.get("channel_name", "GitGhost")
    wm_path = config.get("watermark_path")
    mark = None
    if wm_path and os.path.exists(wm_path):
        mark = Image.open(wm_path).convert("RGBA")

    def _alpha(img_rgba, factor):
        a = img_rgba.getchannel("A").point(lambda v: int(v * factor))
        out = img_rgba.copy()
        out.putalpha(a)
        return out

    def frames():
        for n in range(total_frames):
            t = n / FPS
            img = _bg(t / max(dur_s, 0.01), accent=accent).convert("RGBA")
            # breathing accent glow behind the mark
            pulse = 30 + int(14 * math.sin(t * 2.4))
            glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            gd = ImageDraw.Draw(glow)
            gd.ellipse((W / 2 - 430, H * 0.34 - 430, W / 2 + 430, H * 0.34 + 430),
                       fill=accent + (pulse,))
            glow = glow.filter(ImageFilter.GaussianBlur(120))
            img = Image.alpha_composite(img, glow)
            # ghost mark pops in fast; name follows early so the card reads
            # even on a ~1.8s beat (critic: wordmark was invisible at 1.5s)
            e_mark = _ease_out(min(1.0, t / 0.6))
            if mark is not None and e_mark > 0:
                side = int(W * (0.40 + 0.05 * e_mark))
                m = _alpha(mark.resize((side, side), Image.LANCZOS), e_mark)
                img.alpha_composite(m, (int(W / 2 - side / 2),
                                        int(H * 0.34 - side / 2)))
            # channel name fades in while the mark settles
            e_name = _ease_out(min(1.0, max(0.0, (t - 0.35) / 0.35)))
            if e_name > 0:
                layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
                ld = ImageDraw.Draw(layer)
                f = _font(124)
                lw = ld.textlength(name, font=f)
                ld.text(((W - lw) / 2 - 3, H * 0.56 + 4), name, font=f,
                        fill=(0, 0, 0, int(200 * e_name)))
                ld.text(((W - lw) / 2, H * 0.56), name, font=f,
                        fill=(245, 247, 246, int(255 * e_name)))
                # accent underline sweeps out under the name
                uw = lw * e_name
                ld.rectangle(((W - uw) / 2, H * 0.56 + 150,
                              (W + uw) / 2, H * 0.56 + 158), fill=accent + (230,))
                img = Image.alpha_composite(img, layer)
            yield img.convert("RGB")
    _pipe_frames(frames(), out_path, dur_s)


def ghost_scene(out_path, dur_s, pose="hover", scale=1.0, accent=(10, 161, 192)):
    """Ghost cameo — drawn, never generated: a spectral blob with two oval
    eyes and an idle bob. Simple geometry keeps him perfectly on-model.

    Poses:
      enter - rises into frame, then hovers
      hover - centered idle bob
      watch - slow approach toward the camera, eyes narrow (creepy)
      exit  - drifts up and away, leaving the frame empty
      peek  - only the top of his head and eyes rise past the bottom edge
    """
    total_frames = int(dur_s * FPS)
    BODY = (238, 246, 250)
    EYE = (16, 20, 26)

    def frames():
        for n in range(total_frames):
            t = n / FPS
            u = t / max(dur_s, 0.01)
            img = _bg(u, accent=accent).convert("RGBA")
            bw, bh = int(300 * scale), int(380 * scale)
            bob = math.sin(t * 2 * math.pi / 2.6) * 12 * scale
            cx = W / 2
            base_y = H * 0.46 + bob
            if pose == "enter":
                base_y += (1 - _ease_out(min(1.0, u / 0.42))) * H * 0.62
            elif pose == "watch":
                grow = 1.0 + 0.18 * u
                bw, bh = int(bw * grow), int(bh * grow)
            elif pose == "exit":
                base_y -= (min(1.0, u / 0.9) ** 2) * H * 0.8
            elif pose == "peek":
                base_y = H + bh * 0.62 - _ease_out(min(1.0, u / 0.9)) * bh * 0.72

            # soft spectral glow behind him (faint when peeking — less reveal)
            glow_a = 46 if pose != "peek" else 22
            glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            gd = ImageDraw.Draw(glow)
            gr = int(max(bw, bh) * 1.25)
            gd.ellipse((cx - gr, base_y - bh * 0.45 - gr,
                        cx + gr, base_y - bh * 0.45 + gr),
                       fill=accent + (glow_a,))
            glow = glow.filter(ImageFilter.GaussianBlur(110))
            img = Image.alpha_composite(img, glow)

            body = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            bd = ImageDraw.Draw(body)
            left, right = cx - bw / 2, cx + bw / 2
            head_top = base_y - bh
            # head dome
            bd.ellipse((left, head_top, right, head_top + bw), fill=BODY + (235,))
            # torso down to the skirt line
            bd.rectangle((left, head_top + bw / 2, right, base_y),
                         fill=BODY + (235,))
            # wavy skirt: three wide overlapping scallops — the horizontal
            # overlap keeps the hem continuous (no tonal seam between shapes)
            sk = int(bh * 0.16)
            ov = int(bw * 0.06)
            for i in range(3):
                sw = bw / 3.0
                x0 = left + i * sw
                bd.ellipse((x0 - ov, base_y - int(sk * 0.8),
                            x0 + sw + ov, base_y + int(sk * 1.15)),
                           fill=BODY + (235,))
            # eyes: vertical ovals; blink on a 3.4s cycle, narrow on watch
            narrow = 0.72 if pose == "watch" else 1.0
            blink = (t % 3.4) < 0.12
            eye_h = int((10 if blink else 54) * scale * narrow)
            ew = int(30 * scale)
            for sx in (-1, 1):
                ex = cx + sx * int(bw * 0.20) - ew / 2
                ey = base_y - bh * 0.44
                bd.ellipse((ex, ey - eye_h / 2, ex + ew, ey + eye_h / 2),
                           fill=EYE + (255,))
            img = Image.alpha_composite(img, body)
            yield img.convert("RGB")
    _pipe_frames(frames(), out_path, dur_s)


def product_scene(out_path, footage, crop, dur_s, camera="push", push=1.12,
                  trim_s=1.2):
    """Full-bleed tight crop of the capture with a slow push-in (FFmpeg side).

    crop: (x, y, w, h) in capture coordinates (1080x1920 page space).
    push: max zoom of the push-in — set higher (e.g. 1.5) to land tight on a
    detail like a star counter.
    trim_s: seconds of the capture to skip (nav + load tail + priming sweep,
    written by capture.py into footage/capture_meta.json).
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
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", "%.2f" % trim_s,
                    "-i", footage,
                    "-vf", vf, "-t", "%.2f" % dur_s, "-r", str(FPS), "-an",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "fast",
                    out_path], check=True,
                   capture_output=True, text=True)
