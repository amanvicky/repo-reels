<div align="center">

# 📼 repo-reels

**An autonomous AI studio that turns trending GitHub repos into daily
faceless short-form video — research, script, capture, render, QA, publish.
No human hands.**

*17 specialized agents · 3 QA layers · machine quality gate · zero-budget stack*

[![tests](https://img.shields.io/badge/tests-33%20passing-brightgreen)](tests/)
[![python](https://img.shields.io/badge/python-3.10%2B-blue)](requirements.txt)
[![license](https://img.shields.io/badge/license-MIT-black)](LICENSE)
[![format](https://img.shields.io/badge/output-1080x1920%2030fps-ff69b4)](pipeline/quality_gate.py)

</div>

---

You want to run a faceless dev channel. Every single day you need: a repo
worth covering, a script that doesn't sound like AI slop, real footage of the
real repo, a rendered vertical video, a judgment of whether it's actually
good, and a post that follows platform rules. Done by hand, that's a team.
**This repo is that team** — 17 agents that hand work to each other through
files, gates, and verdicts, ending in a publish-ready MP4.

This is not a folder of prompts. It's a **working factory**: real Playwright
captures, deterministic Pillow→ffmpeg rendering, a machine quality gate that
physically rejects bad renders, and agents that read extracted frames with
their own eyes before anything ships.

## The loop

```mermaid
flowchart LR
    A["🕵 trend-scout<br/>velocity research"] --> B["🎥 footage-director<br/>capture + CROP SHEET"]
    B --> C["✍️ scriptwriter<br/>hook library"]
    C --> D{"copy-doctor ∥ fact-checker"}
    D --> E["📐 retention-architect<br/>watch-through arc"]
    E --> F["🎬 render<br/>make_video.py"]
    F --> G{"video-critic ∥ audio-director"}
    G -->|fix, max 3 loops| H["editor / motion-designer"]
    H --> G
    G -->|PASS| I["📣 channel-manager<br/>publish decision tree"]
    I --> J["💬 engagement-strategist ∥ 📬 maker-outreach"]
```

Weekly desks (not per-video): **growth-analyst** (pattern review, one change
per week) and **algorithm-analyst** (platform intelligence, every claim
tagged CONFIRMED / CONSENSUS / SPECULATION). Everything is routed by the
**super-producer** — the only agent that decides, and the only one you talk to.

## The roster — 17 agents, 4 desks

| Production | What they own |
|---|---|
| `super-producer` | showrunner: routes everyone, holds decision rights, caps fix loops at 3 |
| `trend-scout` | picks repos on star **velocity**, not vanity totals; kills weak picks; every fact sourced |
| `footage-director` | Playwright captures, frame-by-frame QC, returns a **CROP SHEET** of verified crop boxes |
| `scriptwriter` | hook formula library, ≤12-word spoken rhythm, mandatory unslop self-pass |
| `motion-designer` | the render engine: kinetic typography, count-up stats, product crops (Pillow → ffmpeg) |
| `editor` | owns the critique→fix loop; smallest correct change, proven with fresh frames |

| Quality (each has veto) | |
|---|---|
| `video-critic` | extracts and **reads actual frames**; partial glyph = automatic FAIL |
| `audio-director` | words-per-second pacing verdicts per beat, music-bed balance, silence audit |
| `copy-doctor` | hunts AI tells (stock verbs, hedging stacks, "not just X" constructions) |
| `fact-checker` | audits every claim against the live primary source, same day |

| Trending | |
|---|---|
| `retention-architect` | open loops, re-hook ladder every 8–12s, the seamless-loop ending trick |
| `engagement-strategist` | pinned comment + first-hour reply tree, paste-ready |
| `maker-outreach` | turns the repo's author into a distributor — credit-first, one follow-up max |
| `algorithm-analyst` | what the platforms reward **this week**; speculation never enters the change list |

| Ops | |
|---|---|
| `channel-manager` | post text, unlisted-first publish tree, slot system (warm-up → 2/day) |
| `growth-analyst` | metrics ledger, double-down/kill calls, exactly ONE change per week |
| `pipeline-engineer` | keeps the factory alive; never weakens a gate to hide a symptom |

## Three layers of "not embarrassing"

1. **Schema validation** — `pipeline/schema.py` rejects banned AI phrases,
   >13-word sentences, unknown footage types, missing pacing, before anything runs.
2. **Machine gate** — `pipeline/quality_gate.py` physically fails a render on
   wrong resolution, duration drift >1.5s, missing audio, decode errors, mean
   volume outside [-35, -5] dB, or oversized post text. Bad renders are moved
   to `output/FAILED/`, not shipped.
3. **Agent critics** — the video-critic reads extracted frames like a harsh
   senior editor and returns a severity-tagged verdict; the fix loop reruns
   until score ≥8.0 or 3 loops, whichever comes first.

## Quick start

```bash
git clone https://github.com/amanvicky/repo-reels
cd repo-reels
pip install -r requirements.txt
playwright install chromium        # real-page capture
export PATH="$PATH:<your ffmpeg bin>"   # Windows: winget install Gyan.FFmpeg

# one project = one folder with a script.json (see projects/astryx/script.json)
python pipeline/make_video.py --project projects/my-repo --dry-run  # validate script
python pipeline/make_video.py --project projects/my-repo            # full run → output/final.mp4
```

Publishing (official YouTube Data API only, **first upload always unlisted**):

```bash
# put your OAuth client secret at secrets/youtube_client_secret.json (gitignored)
python pipeline/publish_youtube.py --auth
python pipeline/publish_youtube.py --project projects/my-repo
```

**Bring the agents into your ZCode-style harness:** copy `.zcode/agents/*.md`
into your workspace's agent directory — each file is a self-contained brief
with tools, craft rules, and its exact input/output contract.

## What's inside

```
pipeline/     the factory — capture, voice, captions, render, gate, scheduler, publish
.zcode/agents/  the 17-agent studio (self-contained briefs, flat routing)
style/        STYLE_GUIDE.md (script law) + STRATEGY.md (growth operating manual)
projects/     one folder per video: script.json → footage → audio → output
docs/         design specs, incl. the upcoming narrative series
tests/        33 tests — engine changes stay green
```

## Honest limitations

- **Windows-first.** Font paths and the ffmpeg PATH line in the agent briefs
  are machine-specific; port them to yours in one pass.
- **Voice is edge-tts** (free); it auto-upgrades to ElevenLabs if you add a key.
- **Instagram is deliberately manual** — the publish leg is YouTube's official
  API only. No account automation, ever.
- **One format today**: repo reels (~40s, hook → proof → CTA). A narrative
  series ("Dev & Ghost") is specced in `docs/` and not yet implemented.

## Roadmap

- [ ] Dev & Ghost — narrative series with generative takes (spec committed)
- [ ] Instagram Graph API publishing (Phase 3)
- [ ] YouTube Analytics API wired into `growth-analyst`'s weekly ledger

## License

MIT — see [LICENSE](LICENSE). The ghost is right.
