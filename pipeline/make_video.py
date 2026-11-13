"""Orchestrator: script.json -> captured -> voiced -> captioned -> rendered -> gated."""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
ALL_STAGES = ["capture", "voice", "captions", "render", "post_text", "gate"]


def run(project_dir, stages=None, dry_run=False):
    from pipeline.schema import load_and_validate
    script = load_and_validate(os.path.join(project_dir, "script.json"))
    if dry_run:
        return {"ok": True, "stages": []}
    stages = stages or ALL_STAGES
    done = {}
    if "capture" in stages:
        from pipeline.capture import capture_all
        done["capture"] = capture_all(script, project_dir)
    if "voice" in stages:
        from pipeline.voice import synthesize
        done["voice"] = synthesize(script, project_dir)
    if "captions" in stages:
        from pipeline.captions import write_captions
        cfg = json.load(open("brand/config.json", encoding="utf-8"))
        tl = json.load(open(os.path.join(project_dir, "audio", "timeline.json"),
                            encoding="utf-8"))
        done["captions"] = write_captions(tl, script, cfg, project_dir)
    if "render" in stages:
        from pipeline.render import render
        done["render"] = render(script, project_dir)
    if "post_text" in stages:
        from pipeline.post_text import write_post_text
        cfg = json.load(open("brand/config.json", encoding="utf-8"))
        done["post_text"] = write_post_text(script, cfg, project_dir)
    if "gate" in stages:
        from pipeline.quality_gate import run_gate
        done["gate"] = run_gate(script, project_dir)
        if not done["gate"]:
            return {"ok": False, "stages": stages, "detail": done}
    return {"ok": True, "stages": stages, "detail": {k: str(v)[:120] for k, v in done.items()}}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--project", required=True)
    ap.add_argument("--stages", default=",".join(ALL_STAGES))
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    print(json.dumps(run(a.project, a.stages.split(",") if not a.dry_run else None,
                         dry_run=a.dry_run), indent=2, default=str))
