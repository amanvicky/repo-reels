"""Ready-to-paste post text: YouTube title/description + IG caption."""
import json
import os

BASE_TAGS = ["#github", "#opensource", "#coding", "#programming", "#developer"]


def _fmt_stars(n):
    return "%.1fk" % (n / 1000.0) if n >= 1000 else str(n)


def _write_intro_post_text(script, config, project_dir):
    """Channel-trailer post text — no repo, no stars, no process talk."""
    hook = script["beats"][0]["narration"]
    handle = config.get("handle", "")

    yt_title = "Meet GitGhost — he ships code stories while you sleep"
    yt_desc = (
        "%s\n\n"
        "Every day: one real open-source repo, told like a story. "
        "And soon — a new hire joins. His name is Ghost.\n\n"
        "Subscribe %s for one killer repo every day.\n\n"
        "%s"
        % (hook, config["yt_handle"],
           " ".join(BASE_TAGS + ["#codestories"])))
    tags = " ".join(BASE_TAGS + ["#codestories"])
    ig_caption = (
        "%s 👻\n\n"
        "What this page is:\n"
        "→ one real open-source repo, every day\n"
        "→ stars, forks, drama, the weird one-file wonders\n"
        "→ and soon: a new hire. His name is Ghost. His supervisors "
        "don't last.\n\n"
        "For developers who read changelogs for fun. You know who you are.\n\n"
        "%s\n\n%s · %s 👻\n\n%s"
        % (hook, config["outro_cta"], handle, config["signoff"], tags))
    assert len(ig_caption) <= 2200, "IG caption too long"

    out_dir = os.path.join(project_dir, "output")
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "post.md")
    with open(path, "w", encoding="utf-8") as f:
        f.write("YT_TITLE: %s\n\nYT_DESCRIPTION:\n%s\n\nIG_CAPTION:\n%s\n"
                % (yt_title, yt_desc, ig_caption))
    return path


def write_post_text(script, config, project_dir):
    if script.get("kind") == "intro":
        return _write_intro_post_text(script, config, project_dir)
    repo_short = script["repo"].replace("https://github.com/", "")
    stars = _fmt_stars(script["meta"].get("stars", 0))
    hook = script["beats"][0]["narration"]

    yt_title = ("%s — %s stars ⭐" % (repo_short.split("/")[-1], stars))[:100]
    yt_desc = (
        "%s\n\nRepo: %s\n%s %s\n\nSubscribe %s for a new repo every day.\n\n"
        "#github %s #opensource" % (hook, script["repo"],
                                    config["signoff"][0].upper() + config["signoff"][1:],
                                    "👻", config["yt_handle"], script["meta"].get("topic", "")))
    topic_tag = "#" + str(script["meta"].get("topic", "ai")).replace("-", "")
    tags = " ".join(BASE_TAGS[:4] + [topic_tag])
    handle = config.get("handle", "")
    credit = ("%s · %s 👻" % (handle, config["signoff"])) if handle \
        else (config["signoff"] + " 👻")
    ig_caption = (
        "%s 👻\n\n⭐ %s stars | %s\n🔗 Link in bio — repo: %s\n\n%s\n\n%s\n\n%s"
        % (hook, stars, script["meta"].get("language", ""), repo_short,
           config["outro_cta"] if "outro_cta" in config else script["cta_text"],
           credit, tags))
    assert len(ig_caption) <= 2200, "IG caption too long"

    out_dir = os.path.join(project_dir, "output")
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "post.md")
    with open(path, "w", encoding="utf-8") as f:
        f.write("YT_TITLE: %s\n\nYT_DESCRIPTION:\n%s\n\nIG_CAPTION:\n%s\n"
                % (yt_title, yt_desc, ig_caption))
    return path


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--project", required=True)
    a = ap.parse_args()
    script = json.load(open(os.path.join(a.project, "script.json"), encoding="utf-8"))
    cfg = json.load(open("brand/config.json", encoding="utf-8"))
    print(write_post_text(script, cfg, a.project))
