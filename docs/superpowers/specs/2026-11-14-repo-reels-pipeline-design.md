# Repo Reels Channel — Full Automation Pipeline Design

**Date:** 2026-11-14
**Status:** Awaiting user review

## 1. Vision

A faceless short-form channel on **Instagram Reels + YouTube Shorts** about trending
GitHub repositories and new AI tools. The user's only jobs, ever:

1. Create the new Instagram account and switch it to **Creator** (one-time, ~5 min)
2. Complete the one-time platform logins/OAuth when the setup script asks (~15 min)
3. Keep the PC on around posting slots

Everything else — finding repos, researching, scripting, voiceover, captions, editing,
rendering, post text, timing, publishing, warm-up pacing — is fully automated with
**zero human review before posting** (full hands-off mode).

**Hard quality bar:** every video must feel like it was made by an experienced tech
creator — real footage, expert-level specifics, human speech rhythm. Nothing on screen
is ever AI-generated imagery.

**Cost: $0/month.** Official platform APIs only (no botting — a new account using
unofficial automation gets banned).

## 2. Goals and Non-Goals

**Goals**
- Repo URL (or autopicked trending repo) → published Reel + Short at an optimal slot, fully automated
- Veteran-creator craft: hook-first scripts, cut-on-emphasis editing, word-synced captions
- Real repo footage only (Playwright screen recordings); AI b-roll and avatars banned
- Swap-ready modules: voice engine (edge-tts → ElevenLabs later) and render engine (FFmpeg → Remotion later) are replaceable without touching the rest
- Automated quality gates replacing the human safety net
- Hybrid connectivity: all content-transformation steps run locally; the internet is
  used only where irreplaceable (see §15)

**Non-Goals (v1)**
- Long-form YouTube videos (may be added after traction)
- Non-English content
- Comment-replying automation (manual; STRATEGY.md covers engagement habits)
- Unofficial login-automation on Instagram (ban risk — excluded permanently)

## 3. Architecture

```
                     ┌──────────────────────────────────────────────────────┐
                     │                     QUEUE                            │
  [trending.py] ────▶│ queue.json  (repo candidates, ranked)                │
  daily GitHub       └──────────────┬───────────────────────────────────────┘
  trending + star                   │ next slot fires
  velocity ranking                  ▼
                     ┌──────────────────────────────────────────────────────┐
   repo URL ────────▶│ RESEARCH + SCRIPT  (ZCode in-session, guided by      │
   (or from queue)   │ STYLE_GUIDE.md)  → projects/<name>/script.json       │
                     └──────────────┬───────────────────────────────────────┘
                                    ▼
        [capture.py]  Playwright records the real repo (scrolls, code, stars)
                                    ▼
        [voice.py]    edge-tts narration, per-beat pacing → audio + word timings
                                    ▼
        [captions.py] word timings + script → ASS karaoke captions
                                    ▼
        [render.py]   FFmpeg → 1080×1920 MP4 (zooms, pans, captions, music, outro)
                                    ▼
        [post_text.py] caption + hashtags + YouTube title/desc/tags → post.md
                                    ▼
        [quality_gate.py] machine checks; fail ⇒ park + log, never post
                                    ▼
        [publish_youtube.py]          [publish_instagram.py]
        YouTube Data API,            Instagram Graph API,
        scheduled via publishAt      scheduled at slot time
                                    ▲
        [scheduler.py]  slot engine + warm-up pacing + token refresh (Task Scheduler job)
```

## 4. Folder Layout

```
Instagram-Videos/
├── pipeline/
│   ├── trending.py        # daily: GitHub trending + search API → ranked queue.json
│   ├── capture.py         # Playwright repo footage → projects/<name>/footage/
│   ├── voice.py           # edge-tts → audio/voice.mp3 + audio/timings.json
│   ├── captions.py        # → captions.ass (word-synced, color-pop active word)
│   ├── render.py          # FFmpeg → output/final.mp4 (1080×1920, 30fps)
│   ├── post_text.py       # → output/post.md (IG caption + YT title/desc/tags)
│   ├── quality_gate.py    # integrity checks; writes output/GATE_PASS or gate.log
│   ├── publish_youtube.py # OAuth once; upload Short; publishAt scheduling
│   ├── publish_instagram.py # Graph API Reels publish
│   ├── scheduler.py       # slot engine, warm-up mode, token refresh, orchestrates a run
│   └── make_video.py      # one repo URL → rendered + gated video, ready folder
├── brand/
│   ├── config.json        # channel name, accent color, font path, outro text, music
│   └── assets/            # font .ttf, outro card, watermark, default music track
├── style/
│   ├── STYLE_GUIDE.md     # script rules: hooks, banned AI-phrases, pacing, specifics
│   └── STRATEGY.md        # growth operating manual (see §9)
├── projects/<repo-name>/  # script.json, footage/, audio/, captions.ass, output/
├── queue/                 # queue.json, posting_slots.json, published_log.json
├── secrets/               # OAuth tokens (gitignored)
├── setup/                 # setup_check.py + guided one-time setup walkthroughs
├── docs/superpowers/specs/
└── requirements.txt
```

## 5. The Video (~40s Recipe)

| Time | Beat | Screen |
|------|------|--------|
| 0–2s | Hook — bold claim with a number or contrarian angle | Punch zoom onto repo star count |
| 2–8s | What it is, one sentence | Repo header + smooth README scroll |
| 8–25s | 2–3 killer features with real specifics | Real code / README sections, zoom on key lines |
| 25–35s | Proof — stars, downloads, who uses it | Numbers + the repo's own demo GIF |
| 35–42s | CTA ("Full list in bio — follow for daily finds") | Branded outro card |

Full-bleed vertical crop of the real repo page with slow pan + zoom, word-by-word
bold captions (active word color-popped), music bed ducked under the voice
(sidechain), cuts every 1.5–3s synced to emphasis.

**script.json schema (v1):**
```json
{
  "repo": "https://github.com/owner/name",
  "meta": {"stars": 47200, "language": "Python", "hook_number": "47k"},
  "beats": [
    {
      "id": "hook",
      "narration": "This free repo quietly replaced a $20-a-month tool.",
      "footage": "hero_stars.mp4",
      "camera": "punch_in",
      "pacing": {"rate": "-8%", "pause_after_ms": 300}
    }
  ],
  "cta_text": "Follow for one killer repo every day",
  "caption_style": "word_pop"
}
```

## 6. Craft System (the "not AI-made" guarantee)

Coded in `style/STYLE_GUIDE.md`, enforced on every script:

- **Hook formulas:** number-flex, contrarian claim, pain-point question — never "In today's world…"
- **Banned AI-isms:** "game-changer", "dive in", "unleash", "revolutionize", "let's explore"
- **Spoken-word rules:** ≤12-word sentences, contractions, one idea per beat, write for the ear
- **Expertise signals:** every script must cite ≥3 concrete facts (star counts, commands, benchmarks, comparisons)
- **Delivery:** per-beat TTS rate/pitch; pause before punch lines; faster mid-video pace
- **Edit rhythm:** every beat carries a camera move (punch-in / pan / hold+highlight); cuts land on emphasized words
- **Identity:** same font (Inter ExtraBold), accent color, watermark, outro card on every render

## 7. Distribution

**YouTube** — official Data API. One-time OAuth in browser; refresh token persists.
Uploads as Shorts (1080×1920 auto-detected), title/desc/tags from post.md,
`scheduled` privacy with `publishAt` at the chosen slot. Quota allows ~6 uploads/day.

**Instagram** — official Graph API. Requires the new account switched to **Creator**
and linked to a Facebook Page (setup walkthrough in `setup/`). Long-lived token
(~60 days) auto-refreshed by scheduler.py. Publishes Reels with caption. Limit 25/day — far above our cadence.

**Slot engine + warm-up.** A brand-new account posting aggressively looks spammy and
gets throttled, so:
- **Weeks 1–2:** 1 post/day at the single best slot
- **Week 3+:** 2 posts/day (lunch + evening)
- Slot times target a global English dev audience: US lunch (~12–1pm ET), US evening
  (~7–9pm ET), India evening (~7–10pm IST). scheduler.py picks the next free slot,
  never double-books, and records everything in `queue/published_log.json`.

**Full hands-off quality gates** (machine checks before any publish):
- final.mp4 exists, non-corrupt, exactly 1080×1920, duration within ±1.5s of script estimate
- Audio track present, loudness in sane range (not silent, not clipping)
- captions.ass applied (frame sampled mid-video shows caption region non-empty)
- post.md has caption ≤2200 chars, title ≤100 chars, 3–6 hashtags

Any failure ⇒ video parked in `projects/<name>/output/FAILED/`, error logged, the slot
is released to the next queued video. No human needed.

## 8. Trending Autopilot

`trending.py` runs daily (Task Scheduler): pulls GitHub Trending (daily/weekly) plus
search queries by topic filters, computes a "Reel-worthiness" score (star velocity,
freshness, how visual/demo-able it is, audience size of its category), and maintains
`queue/queue.json` with ~10 candidates ranked. The user may paste any repo link to
jump the queue; otherwise the top candidate at each slot becomes the next video.

## 9. Growth Operating Manual (STRATEGY.md)

Hook in first 1.5s; 30–45s length for completion rate; save-bait CTAs (saves + shares
weigh heaviest in the current Instagram ranking); native uploads to each platform
(never cross-post with watermarks); first-hour comment replies (manual habit);
weekly metrics review — 3-second hook rate, completion, saves, shares — with a simple
"double down on what worked" decision rule.

## 10. Error Handling

- Repo page fails to load → fallback: Playwright screenshots + Ken Burns zoom pans
- edge-tts network failure → retry with backoff (3×); missing word boundaries → estimated evenly across the beat
- OAuth token expired → scheduler refreshes automatically; refresh failure ⇒ publish skipped + logged (never crashes the queue)
- Upload API failure → 3 retries with backoff; video re-queued for next slot
- Corrupt queue.json → rebuilt from published_log.json
- setup_check.py verifies python, ffmpeg, playwright, fonts, tokens — prints exact one-line fixes

## 11. Testing

- Every stage runs standalone against a sample project (e.g. `voice.py` alone on script.json)
- `make_video.py --dry-run` validates script.json schema without rendering
- Golden-sample test: one reference repo renders pixel-stable output across changes
- First real YouTube upload goes out **unlisted** as a dry-run before the first public post
- Quality gate has its own unit tests (malformed render fixtures must fail the gate)

## 12. One-Time Setup (user's only manual work)

1. Create the Instagram account; **switch to Creator immediately**; add bio, profile
   picture, follow ~10 relevant accounts (helps the algorithm classify the account)
2. Run `setup/setup_check.py` — installs/verifies ffmpeg (winget), playwright chromium, pip deps
3. YouTube: browser opens once, user logs in, refresh token saved
4. Instagram/Facebook: guided walkthrough (create FB Page, link account, create Meta
   app, generate long-lived token) — every click documented in `setup/`
5. Task Scheduler jobs registered (trending daily; scheduler every 15 min)

## 13. Build Phases

- **Phase 1 — Core video pipeline:** script → capture → voice → captions → render →
  post.md. Deliverable: first finished test video for a real repo, reviewed by user.
- **Phase 2 — YouTube automation + scheduler:** OAuth, publishAt slots, quality gate,
  Task Scheduler jobs. Deliverable: one auto-published (unlisted) Short.
- **Phase 3 — Instagram Graph API + trending autopilot + warm-up:** IG publishing,
  trending.py, slot engine with warm-up pacing. Deliverable: first auto-published Reel.

## 14. Honest Limitations

- The voice is synthetic (free stack). It sounds like a creator narration, but
  forensic analysis could identify it as TTS. Voice module is swappable to ElevenLabs later.
- Auto-posting requires the PC on around slots; sleeps = missed slot (next slot recovers).
- A fully hands-off channel can occasionally publish a mediocre video; the quality
  gate prevents *broken* videos, not mediocre ones. Weekly STRATEGY.md reviews are
  the user's lever on quality.

## 15. Online vs Offline Dependency Map (decided)

**Online only where irreplaceable — offline everywhere else.**

Online (per video: fetch → voice → publish, three touches):
- Repo research + trending autopilot (content lives on GitHub)
- Playwright capture of the real repo pages
- edge-tts voice synthesis (cloud neural voices are what make it free AND
  human-sounding; true offline TTS fails the quality bar)
- YouTube / Instagram publishing

Offline (the entire factory):
- Captions, rendering/editing, post text, quality gates, scheduling logic
- All tuning and re-styling: once a project is captured, its folder is a complete
  cache — re-renders with new fonts/colors/pacing/hooks run fully offline in minutes

If the internet drops mid-pipeline: finished captures keep rendering and restyling;
only the next fetch/voice/publish waits. If edge-tts ever breaks, the voice module
is swappable by design.

## 16. Brand Decisions (locked)

- **Channel name: GitGhost** — display name "GitGhost" on both platforms.
  `@gitghost` taken; handle attempt order (same on both platforms, try on
  Instagram first): `@thegitghost` → `@gitghosthq` → `@gitghostdaily` →
  `@itsgitghost` (all verified free on YouTube)
- **Identity:** faceless ghost curator — "the ghost that finds the best repos"
- **Visuals:** dark theme (brand black #1C1C1A), **brand cyan accent #0CAFDA**
  (updated from initial spectral green — user supplied the official logo),
  Inter ExtraBold captions, ghost watermark + outro card,
  sign-off line: "another find from the ghost"
- **Bio (both platforms):** "The ghost that finds the best GitHub repos 👻
  Daily repos + AI tools"
- **Logo (official, v2):** user-supplied outline ghost with a git-commit graph
  inside, lowercase "gitghost" wordmark (white on #323232, cyan #0AA1C0 accent).
  Source: `brand/assets/gitghost_logo_v2.png` (canonical copy at
  `gitghost_logo_original.png`). Derivatives via cyan-pixel detection
  (`make_logo_variants.py`): `gitghost_avatar.png` 640×640 ghost-only,
  `gitghost_watermark.png` 150×150 transparent + glow. Banner
  (`make_banner.py`) regenerated from v2 mark. V1 tentacle design + earlier
  spectral-green ghosts kept as spares.
