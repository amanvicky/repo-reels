# Dev & Ghost — Narrative Series Design

Date: 2026-11-27
Status: approved concept, pending implementation plan
Reference recipe: Higgsfield "How I Make Gary" (@alberteinsteinjr, 6.3M views / 39 days)
Live pattern reference: [@everyonemeetgary](https://www.instagram.com/everyonemeetgary/) — "Real science. Terrible ideas. He suffers. You learn."

## Concept

Dev is the only employee willing to supervise the company's AI coding agent,
Ghost. Every episode: one absurd amount of one real dev behavior. The agent
never breaks — Dev does. He takes the blame and is terminated, wordless, every
episode. Each episode hires a new Dev with an incremented number. Ghost is the
constant; he survives everything.

Runs on the GitGhost account (same account decision) as a second format
alongside repo reels.

## The number (consecutive, from #1)

Episode N = Supervisor #N. The counter starts at 1 and increments every
episode — no fake retroactive history.

- Episode 1 tagline: "This is Dev. Supervisor #1. He won't be the last."
- Episode N tagline (N ≥ 2): "This is Dev. Supervisor #N. Don't ask about #N-1."

Why consecutive beats Gary's fake-history: new viewers get a complete binge
archive, the graveyard grows in real time, and the comment bait ("RIP Dev #7",
"how many is this now") compounds weekly. The episode number IS the supervisor
number — one number to track everywhere (caption, counter, tagline).

## Characters

### Dev (human)
- The generated character sheet is the canon reference: full-body turnaround
  (front/side/back), 8-expression grid, 3 pose studies. All-gray fit: heather
  hoodie, white tee hem, gray joggers, gray/white high-tops, black wristwatch.
- **No accent color on the character — ever.** The accent lives in the edit
  (counter, termination overlay). Every colored prop on the character is a
  reroll fight; overlay color is free and never off-model.
- Personality: earnest, tired, always one step behind Ghost. Never speaks.

### Ghost (the agent)
- Named Ghost: GitGhost the channel now has an in-fiction reason to exist.
- Design constraint (two-character consistency solved in advance): a simple
  floating rounded white cube with two oval eyes, soft glow, subtle idle bob.
  No limbs, no mouth, no complex materials. Emotion is animation (tilt, eye
  width, float speed), not geometry.
- He is the only "clean" thing in frame — reads as "the AI is pristine; the
  human is blamed."
- Never speaks. Survives every termination.

## Episode structure (Gary's 8 beats)

1. **0–3s hook:** "What if [absurd amount]?" + paradox naming the real danger
   without spoiling the termination. Example: "The agent won't break prod.
   Dev will."
2. **Tagline:** per the numbering section above.
3. **Dose ladder — 4 rungs, visible counter on screen.** Each rung, in order:
   what Ghost does → one real fact → one literal visual gag → one dry line.
4. **Re-hook every 10–15s** ("It gets worse at turn 50.")
5. **Twist:** the real danger is never the agent — it's what Dev stopped
   checking.
6. **Wordless termination:** Dev freezes mid-frame; terminal overlay types
   `Process terminated (exit 137)`; Ghost blinks and floats on. No gore, no
   drama.
7. **One real tip** the viewer can use tomorrow.
8. **Callback to the opening + "Follow for more."**

### Voice rules
- One deadpan narrator addressing Dev like a bored HR manager. Ghost never
  speaks; Dev never speaks.
- Lines 4–12 words. No "Here's the thing", no "Plot twist", no banned-phrase
  list from schema.py.
- Every number real and sourced (context-switching cost, on-call incident
  studies, caffeine half-life — whatever the episode topic needs).
- Narration returned as numbered lines with emotion tags ([deadpan],
  [cheerful], [quietly]) and a one-sentence shot description per line.

## Production architecture (zero-budget hybrid)

- **Generative layer (free tiers only):** character takes, 5–7s each,
  generated at the real length of their narration line. Never stretch with
  slow motion. ~6 takes per episode. 1–2s run-up before the key action
  (models start the first motion late). Camera chest-up or wider. All text,
  counters, and labels go on in the edit — never in the generation prompt.
- **Assembly layer (existing pipeline, reused):** `voice.py` narration,
  `captions.py` word-pop captions, `overlays.py` counter + termination
  overlay, `render.py` final cut, `quality_gate.py` gate, `scheduler.py`
  posting. Repo-reel format stays untouched; this is a second script type.
- **Free-tier stack:** Veo 3 Fast via Gemini (~3 videos/day) primary;
  Kling (~66 credits/day) image-to-video for reference-locked takes; Hailuo
  (~50 credits/day) reroll fallback. Vidu excluded (non-commercial license).
  Throughput: ~5–6 takes/day ⇒ 1 episode per ~2 days ⇒ 2–3 episodes/week.
- **Watermark handling:** free exports are corner-stamped; render applies a
  slight crop/reframe. Unfixable takes reroll on Hailuo.

## Consistency protocol

Three reference locks, passed with every generation:
1. Dev full-body turnaround (generated ✓)
2. Dev 8-expression face grid (generated ✓)
3. Ghost entity sheet — 4 views, 3 eye-states, on gray (to generate)

Plus one shared negative-constraint block appended to every prompt: hair
shape, gray-fit hex values, exactly two hands, no text/labels/logos anywhere,
no other people, Ghost's exact geometry and eye count, pockets flat and empty.

## Cadence & channel integration

- Fixed slot: **Sundays 19:30 IST** on the GitGhost account. One series post
  per week until 4 episodes have data.
- Caption convention: `Dev #N | <topic>` + series tagline block:
  "He supervises. Ghost ships. Dev suffers." + save-bait CTA.
- Native uploads only; YouTube gets its own file via `publish_youtube.py`.
- GitGhost content mix reviewed after episode 4; series earns more slots only
  on completion-rate evidence.

## Episode 1

Topic: **"What if the AI agent ran 100 turns unsupervised?"**
- Ladder rungs at turns 1 / 10 / 50 / 100, turn counter on screen.
- Twist: Ghost's code was fine the whole way down — Dev's 3am "quick fix"
  is what shipped.
- Termination: Dev freezes mid-frame, `Process terminated (exit 137)`.
- Tip: one real supervised-autonomy practice (e.g. require human approval on
  any migration-touching diff).

## Repo build items

1. `style/DEV_STYLE_GUIDE.md` — structure, voice, numbering, consistency
   rules above, in the same shape as STYLE_GUIDE.md.
2. Episode script schema — a `validate_episode_script()` in `schema.py` as a
   second document type (not a mutation of the repo validator): beat ids
   `hook/tagline/rung_1..4/rehook/twist/termination/tip/cta`, turn counter
   metadata, termination overlay spec, same banned-phrase and 12-word rules.
3. `projects/dev_series/` — `locks/` (reference images), `takes/` (generated
   clips per episode), `episodes/NNN/` (script.json, takes manifest, render).
4. Producer variant — `DevEpisode` brief for the super-producer agent:
   research → script per DEV_STYLE_GUIDE → take list (per-line shot prompts
   with the negative-constraint block) → assembly via existing pipeline →
   video-critic gate.
5. `overlays.py` — turn counter and termination overlay scene types; watermark
   crop option in `render.py`.

## Success metrics (reviewed after episode 4)

- 3-second hook rate ≥ 70% (channel-wide target)
- Completion ≥ 80% on ≤40s episodes
- Comments referencing the counter or Ghost's survival (series-specific
  retention signal)
- Save + share rate vs repo reels on the same account (format comparison)
