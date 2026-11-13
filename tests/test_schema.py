import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from pipeline.schema import validate_script

MIN = {
    "repo": "https://github.com/owner/name",
    "meta": {"stars": 47200, "language": "Python"},
    "beats": [
        {"id": "hook", "narration": "Forty-seven thousand developers use this.",
         "footage": "hero_stars", "camera": "punch_in",
         "pacing": {"rate": "-8%", "pause_after_ms": 350}},
        {"id": "cta", "narration": "Save this one.", "footage": "outro",
         "camera": "hold", "pacing": {"rate": "-4%", "pause_after_ms": 0}},
    ],
    "cta_text": "Follow for daily repos",
    "caption_style": "word_pop",
}

def test_valid_script_passes():
    assert validate_script(MIN) == []

def test_missing_repo_fails():
    bad = {k: v for k, v in MIN.items() if k != "repo"}
    errs = validate_script(bad)
    assert any("repo" in e for e in errs)

def test_bad_footage_name_fails():
    bad = dict(MIN, beats=[dict(MIN["beats"][0], footage="ai_slop")])
    errs = validate_script(bad)
    assert any("footage" in e for e in errs)

def test_banned_phrase_fails():
    bad = dict(MIN, beats=[dict(MIN["beats"][0], narration="This game-changer is amazing")])
    errs = validate_script(bad)
    assert any("banned" in e for e in errs)

def test_long_sentence_fails():
    bad = dict(MIN, beats=[dict(MIN["beats"][0],
        narration="This is a really long sentence that just keeps going and going and going well past twelve words for no reason at all here")])
    errs = validate_script(bad)
    assert any("12 words" in e for e in errs)
