"""script.json validation — the contract every stage relies on."""
import json
import os
import re

ALLOWED_FOOTAGE = {"hero_stars", "readme_scroll", "code_zoom", "proof_demo", "outro"}
INTRO_FOOTAGE = {"logo", "ghost", "statement", "outro"}
ALLOWED_CAMERA = {"punch_in", "pan", "hold"}
BANNED = ["game-changer", "dive in", "unleash", "revolutionize", "amazing tool",
          "in today's video", "let's explore"]
REQUIRED_BEAT_IDS = {"hook", "cta"}


def validate_script(data: dict) -> list[str]:
    errs = []
    if not isinstance(data, dict):
        return ["script must be a JSON object"]
    kind = data.get("kind", "repo")
    if kind not in ("repo", "intro"):
        errs.append("kind must be 'repo' or 'intro'")
        return errs
    footage_vocab = ALLOWED_FOOTAGE if kind == "repo" else INTRO_FOOTAGE
    if kind == "repo":
        if not str(data.get("repo", "")).startswith("https://github.com/"):
            errs.append("repo must be a https://github.com/ URL")
        meta = data.get("meta")
        if not isinstance(meta, dict) or "stars" not in meta:
            errs.append("meta.stars (int) is required")
    max_beats = 8 if kind == "repo" else 12
    beats = data.get("beats")
    if not isinstance(beats, list):
        errs.append("beats must be a list of 2-%d beats" % max_beats)
        return errs
    if not (2 <= len(beats) <= max_beats):
        errs.append("beats must be a list of 2-%d beats" % max_beats)
    ids = {b.get("id") for b in beats}
    for rid in REQUIRED_BEAT_IDS:
        if rid not in ids:
            errs.append("missing required beat id: %s" % rid)
    for i, b in enumerate(beats):
        bid = b.get("id", "beat_%d" % i)
        if not b.get("narration", "").strip():
            errs.append("%s: narration is empty" % bid)
        if b.get("footage") not in footage_vocab:
            errs.append("%s: footage must be one of %s" % (bid, sorted(footage_vocab)))
        if b.get("camera") not in ALLOWED_CAMERA:
            errs.append("%s: camera must be one of %s" % (bid, sorted(ALLOWED_CAMERA)))
        n = b.get("narration", "")
        if len(n.split()) > 13:
            errs.append("%s: sentence exceeds 12 words" % bid)
        low = n.lower()
        for phrase in BANNED:
            if phrase in low:
                errs.append("%s: banned AI-phrase %r" % (bid, phrase))
        p = b.get("pacing")
        if not isinstance(p, dict) or "rate" not in p or "pause_after_ms" not in p:
            errs.append("%s: pacing needs rate + pause_after_ms" % bid)
    if not data.get("cta_text", "").strip():
        errs.append("cta_text is required")
    if data.get("caption_style") != "word_pop":
        errs.append('caption_style must be "word_pop"')
    return errs


def load_and_validate(path: str) -> dict:
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    errs = validate_script(data)
    if errs:
        raise ValueError("invalid script.json:\n" + "\n".join(errs))
    return data
