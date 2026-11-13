# GitGhost Script Style Guide

## Hook (0-2s, beat id "hook")
- Pick ONE formula: number-flex ("47,000 developers can't be wrong"), contrarian
  ("You're paying for this. It's free."), pain-point ("Debugging at 2am again?")
- Never: "In today's video", "let's dive in", "game-changer", "unleash",
  "revolutionize", "amazing tool"
- Must contain a concrete number or the repo name

## Body beats
- ≤12-word sentences, one idea per beat, contractions always
- Each body beat needs ≥1 concrete fact: star count, command, benchmark, price, comparison
- 2-3 body beats total; beat ids: "intro", "feature_1", "feature_2", "proof"

## CTA (beat id "cta")
- Use brand CTA from config + save-bait: "Save this before it's gone"

## Voice pacing keys (per beat)
- hook: rate "-8%", pause_after_ms 350
- body: rate "+0%", pause_after_ms 220
- proof: rate "+6%", pause_after_ms 200
- cta: rate "-4%", pause_after_ms 0

## Footage vocabulary
- hero_stars: punch_in | readme_scroll: pan | code_zoom: hold+highlight | proof_demo: pan | outro: card

## Runtime target
- Sum of narration ≤ 38s of speech; total video ≤ 42s
