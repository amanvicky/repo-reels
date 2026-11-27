# GitGhost Script Style Guide (v2)

The law for every script.json. schema.py enforces the hard floor; this guide
is the craft bar above it. scriptwriter writes to it; copy-doctor audits
against it.

## Hook (0-2s, beat id "hook") — the formula library

Pick ONE formula. Must carry a concrete number or the repo name. Must be
defensible in one line.

| Formula | Pattern | Worked example |
|---|---|---|
| number-flex | "<big number> <people/things> can't be wrong" / "X <does Y> at <scale>" | "47,000 developers can't be wrong." |
| contrarian | "You're paying for this. It's free." / "Everyone told you X. It's Y." | "You're paying for this. It's free." |
| pain-point | name the 2am problem in the dev's own words | "Debugging at 2am again?" |
| name-drop | the repo/maker IS the flex | "Meta just open-sourced the design system behind 13,000 apps." |

Hook rules: ≤12 words, rate -8%, pause_after_ms 350. Never "In today's video",
never dead air, never a logo first.

## Banned forever (schema.py enforces the list; taste enforces the cousins)
- Schema list: "game-changer", "dive in", "unleash", "revolutionize",
  "amazing tool", "in today's video", "let's explore".
- Cousins copy-doctor catches: leverage, utilize, unlock, supercharge,
  streamline, elevate, empower, delve, harness; "it's worth noting";
  "not just X — it's Y"; "here's the thing"; "plot twist"; sycophantic openers;
  em-dash chains.

## Body beats
- ≤12-word sentences (schema errors >13), contractions ALWAYS, one idea per
  beat, spoken rhythm — a smart friend at lunch, not a press release.
- Beat ids: "hook", "intro", "feature_1", "feature_2" (optional), "proof",
  "cta". 2-3 body beats total.
- Every body beat carries ≥1 concrete fact: star count, command, benchmark,
  price, comparison — sourced from the research brief.

## CTA (beat id "cta")
- Brand CTA from config + save-bait: "Save this before it's gone."
- rate -4%, pause_after_ms 0.

## Punch text (text scenes)
- ALL-CAPS, 3-5 words, no punctuation. A hit, not a sentence.
- Alternates with product scenes: {"type":"text"} → {"type":"product"} per beat.

## Number contract (non-negotiable)
Narration words ("twenty-seven thousand") ↔ stat scene number (27300) ↔
meta.stars ↔ what the footage shows — all agree or the script is WRONG.
Rounding is honest and consistent. "Today" claims carry a real date.

## Voice pacing keys (per beat)
- hook: rate "-8%", pause_after_ms 350
- body: rate "+0%", pause_after_ms 220
- proof: rate "+6%", pause_after_ms 200
- cta: rate "-4%", pause_after_ms 0

## Scenes per beat
- text punch ↔ product crop alternation; push values 1.1–1.5.
- Exactly one {"type":"stat","number":N,"label":"..."} in proof when stars
  are notable. Crops come VERBATIM from the footage-director's CROP SHEET.
- camera ∈ {punch_in, pan, hold}; footage ∈ {hero_stars, readme_scroll,
  code_zoom, proof_demo, outro}; caption_style "word_pop".

## Runtime target
- Sum of narration ≤38s of speech; total video ≤42s (30–45s hard band).
- No static scene >2.5s; motion carries energy, cuts are hard.
