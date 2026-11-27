"""ASS karaoke captions: white words turn brand-cyan exactly when spoken."""
import json
import os
import re


def _ass_color(hex6):
    # #RRGGBB -> &HAABBGGRR (ASS is BGR, alpha 00 = opaque)
    r, g, b = hex6.lstrip("#")[0:2], hex6.lstrip("#")[2:4], hex6.lstrip("#")[4:6]
    return "&H00%s%s%s" % (b.upper(), g.upper(), r.upper())


def _ts(ms):
    h, rem = divmod(int(ms), 3600000)
    m, rem = divmod(rem, 60000)
    s, cs = divmod(rem, 1000)
    return "%d:%02d:%02d.%02d" % (h, m, s, cs // 10)


MAX_WORDS_PER_EVENT = 5


def write_captions(timeline, script, config, project_dir, windows=None):
    """windows: optional [(start_ms, end_ms)] — captions appear ONLY inside
    these windows (clipped). Used by render v3 so kinetic-text scenes (which
    already show the words big) don't double up with burned captions."""
    accent = _ass_color(config.get("accent", "#0CAFDA"))
    header = (
        "[Script Info]\nScriptType: v4.00+\nPlayResX: 1080\nPlayResY: 1920\n\n"
        "[V4+ Styles]\n"
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, "
        "OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, "
        "ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, "
        "MarginL, MarginR, MarginV, Encoding\n"
        # BorderStyle=4 (libass): one semi-transparent box per line, colour
        # from BackColour, padding = Outline. OutlineColour is fully
        # transparent so no glyph outline is drawn on top of the scrim —
        # without it libass stacks the box per glyph and double-darkens the
        # seams between words.
        "Style: Pop,Segoe UI Black,76,%s,&H00FFFFFF,&HFF101014,&HBF000000,"
        "-1,0,0,0,100,100,1,0,4,10,0,2,70,70,560,1\n\n"
        "[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, "
        "MarginV, Effect, Text\n"
    ) % accent

    # beats whose footage is the outro card skip captions (the card has its
    # own CTA text — burning captions over it looks like a double subtitle)
    script_beats = {b.get("id"): b for b in script.get("beats", [])}
    events = []
    for beat in timeline["beats"]:
        if script_beats.get(beat["id"], {}).get("footage") == "outro":
            continue
        words = beat["words"]
        start_abs = beat["start_ms"]
        # caption events follow SENTENCE boundaries — a chip never mixes two
        # sentences (a 5-word chunk across a sentence break reads garbled)
        sents = [s for s in re.split(r"(?<=[.!?])\s+",
                 script_beats.get(beat["id"], {}).get("narration", ""))
                 if s.strip()]
        counts = [len(s.split()) for s in sents]
        if sum(counts) == len(words):
            groups, wi = [], 0
            for c in counts:
                take = 0
                while take < c:
                    n = min(MAX_WORDS_PER_EVENT, c - take)
                    groups.append(words[wi + take: wi + take + n])
                    take += n
                wi += c
        else:
            groups = [words[i:i + MAX_WORDS_PER_EVENT]
                      for i in range(0, len(words), MAX_WORDS_PER_EVENT)]
        for chunk in groups:
            if not chunk:
                continue
            first_t = start_abs + chunk[0]["t_ms"]
            last_word_end = start_abs + chunk[-1]["t_ms"] + 320  # readability tail
            if windows:
                wins = [w for w in windows if w[1] > first_t and w[0] < last_word_end]
                if not wins:
                    continue
                first_t = max(first_t, min(w[0] for w in wins))
                last_word_end = min(last_word_end, max(w[1] for w in wins))
            # explicit space before each word (except the first) — libass
            # renders karaoke words run-in otherwise ("Metajustopen-sourced").
            # Each word also scale-bounces (50->118->100) at the moment it is
            # spoken: the word-pop that gives reel captions their snap.
            parts, prev = [], first_t
            for j, w in enumerate(chunk):
                t = start_abs + w["t_ms"]
                piece = w["w"] if j == 0 else " " + w["w"]
                rel = max(0, t - first_t)
                pop = ("{\\k%d\\t(%d,%d,\\fscx118\\fscy118)"
                       "\\t(%d,%d,\\fscx100\\fscy100)}"
                       % (max(1, (t - prev) // 10), rel, rel + 110,
                          rel + 110, rel + 200))
                parts.append(pop + piece)
                prev = t
            end = max(last_word_end, prev + 320)
            events.append([first_t, end, "".join(parts)])

    # readability tails must never overlap the next caption event, or two
    # captions draw on top of each other (word jumble)
    for a, b in zip(events, events[1:]):
        if a[1] > b[0]:
            a[1] = b[0]

    path = os.path.join(project_dir, "captions.ass")
    with open(path, "w", encoding="utf-8") as f:
        f.write(header + "\n".join("Dialogue: 0,%s,%s,Pop,,0,0,0,,%s"
                                   % (_ts(st), _ts(en), line)
                                   for st, en, line in events) + "\n")
    return path


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--project", required=True)
    a = ap.parse_args()
    tl = json.load(open(os.path.join(a.project, "audio", "timeline.json"), encoding="utf-8"))
    sc = json.load(open(os.path.join(a.project, "script.json"), encoding="utf-8"))
    cfg = json.load(open("brand/config.json", encoding="utf-8"))
    print(write_captions(tl, sc, cfg, a.project))
