import json, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "pipeline"))
from content import auto_check, lexical_support, model_support, build_pack, draft, export_review_queue, import_review_decisions

SRC = [{"id": "s1", "url": "https://example.org/a", "license": "CC0"}]
TEXTS = {"s1": "The Rock Cafe station in Stroud opened in 1930 and served travelers on Route 66."}
PLACE = {"id": "wd:Q1", "name": "Test Station", "lat": 35.5, "lon": -97.5}
GOOD = {"text": "The Rock Cafe station opened in 1930.", "claims": [{"text": "The Rock Cafe station opened in 1930.", "source_ids": ["s1"]}],
        "status": "draft"}


def test_good_script_passes():
    s, problems = auto_check(GOOD, "drive_by", TEXTS)
    assert problems == [] and s["status"] == "auto_checked"


def test_uncited_sentence_is_flagged():
    bad = {**GOOD, "text": GOOD["text"] + " It was the busiest stop on the road."}
    s, problems = auto_check(bad, "drive_by", TEXTS)
    assert s["status"] == "flagged" and any("not covered" in p for p in problems)


def test_number_not_in_claims_is_flagged():
    bad = {**GOOD, "text": "The Rock Cafe station opened in 1931."}
    s, problems = auto_check(bad, "drive_by", TEXTS)
    assert s["status"] == "flagged"


def test_unknown_source_and_length_flagged():
    bad = {"text": "word " * 70, "claims": [{"text": "x", "source_ids": ["s9"]}], "status": "draft"}
    _, problems = auto_check(bad, "drive_by", TEXTS)
    assert any("unknown source" in p for p in problems) and any("too long" in p for p in problems)


def test_draft_uses_injected_model():
    seen = {}
    def fake_llm(prompt):
        seen["prompt"] = prompt
        return json.dumps({"text": GOOD["text"], "claims": GOOD["claims"]})
    s = draft(PLACE, "drive_by", {"s1": "Opened 1930."}, fake_llm)
    assert s["status"] == "draft" and "[s1] Opened 1930." in seen["prompt"]


def test_only_reviewed_scripts_ship(tmp_path):
    checked, _ = auto_check(GOOD, "drive_by", TEXTS)
    scripts = {(PLACE["id"], "drive_by"): checked}
    q = tmp_path / "queue.csv"
    export_review_queue(scripts, q)
    assert build_pack([PLACE], scripts, SRC)["places"] == []          # not yet approved
    rows = q.read_text().splitlines()
    rows[1] = rows[1].rstrip(",") + ",approved,Reviewer A,"
    q.write_text("\n".join(rows) + "\n")
    import_review_decisions(scripts, q)
    pack = build_pack([PLACE], scripts, SRC)
    assert len(pack["places"]) == 1 and pack["places"][0]["scripts"]["drive_by"]["reviewer"] == "Reviewer A"


def test_decision_without_reviewer_ignored(tmp_path):
    checked, _ = auto_check(GOOD, "drive_by", TEXTS)
    scripts = {(PLACE["id"], "drive_by"): checked}
    q = tmp_path / "queue.csv"
    export_review_queue(scripts, q)
    rows = q.read_text().splitlines()
    rows[1] = rows[1].rstrip(",") + ",approved,,"
    q.write_text("\n".join(rows) + "\n")
    import_review_decisions(scripts, q)
    assert scripts[(PLACE["id"], "drive_by")]["status"] == "auto_checked"


# --- claim-to-source support ---

def test_supported_claim_passes_lexical():
    assert lexical_support("The Rock Cafe in Stroud opened in 1930.", TEXTS["s1"]) == []


def test_wrong_year_not_supported():
    assert any("number" in p for p in lexical_support("The Rock Cafe opened in 1936.", TEXTS["s1"]))


def test_invented_name_not_supported():
    assert any("name" in p for p in lexical_support("Will Rogers ate at the Rock Cafe in Stroud.", TEXTS["s1"]))


def test_unrelated_claim_not_supported():
    assert lexical_support("The building burned down and was rebuilt with sandstone.", TEXTS["s1"])


def test_added_negation_not_supported():
    assert any("negation" in p for p in lexical_support("The Rock Cafe never served travelers on Route 66.", TEXTS["s1"]))


def test_citation_exists_but_source_does_not_support_is_flagged():
    bad = {"text": "The Rock Cafe station opened in 1936.",
           "claims": [{"text": "The Rock Cafe station opened in 1936.", "source_ids": ["s1"]}], "status": "draft"}
    s, problems = auto_check(bad, "drive_by", TEXTS)
    assert s["status"] == "flagged" and any("no cited source supports" in p for p in problems)
    assert s["claims"][0]["support"]["supported_by"] == []


def test_one_supporting_source_is_enough():
    texts = {**TEXTS, "s2": "An unrelated page about Chicago."}
    ok = {**GOOD, "claims": [{"text": GOOD["claims"][0]["text"], "source_ids": ["s2", "s1"]}]}
    s, problems = auto_check(ok, "drive_by", texts)
    assert problems == [] and s["claims"][0]["support"]["supported_by"] == ["s1"]


def test_model_judge_must_quote_source_verbatim():
    claim = "The Rock Cafe station opened in 1930."
    honest = lambda c, src: {"verdict": "supported", "quote": "The Rock Cafe station in Stroud opened in 1930"}
    invented = lambda c, src: {"verdict": "supported", "quote": "It opened its doors in 1930"}
    refuses = lambda c, src: {"verdict": "unsupported", "quote": ""}
    assert model_support(claim, TEXTS["s1"], honest) == []
    assert model_support(claim, TEXTS["s1"], invented) == ["judge quote not found verbatim in source"]
    assert model_support(claim, TEXTS["s1"], refuses) == ["judge: unsupported"]


def test_judge_veto_flags_script():
    refuses = lambda c, src: {"verdict": "contradicted", "quote": ""}
    s, problems = auto_check(GOOD, "drive_by", TEXTS, judge=refuses)
    assert s["status"] == "flagged" and s["claims"][0]["support"]["method"] == "lexical+model"
