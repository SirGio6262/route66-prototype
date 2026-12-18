import sys, pathlib
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from pipeline.fact_check import longest_shared_run, check_claim, check_area

SRC = {"pd": {"id": "pd", "license": "Public domain", "excerpt": "The station was built in 1929 on Route 66."},
       "nom": {"id": "nom", "license": "Facts only"}}


def test_shared_run():
    assert longest_shared_run("a b c d e f g", "x a b c d y") == 4
    assert longest_shared_run("Built in 1929.", "built IN 1929") == 3


def test_copying_is_flagged():
    protected = {"wp": "The station consists of three parts: the office, the covered gas pump area."}
    problems, _ = check_claim("The station consists of three parts: the office and more.", ["nom"], SRC, protected)
    assert any("copies" in p for p in problems)
    ok, _ = check_claim("It has an office, a pump canopy and a garage.", ["nom"], SRC, protected)
    assert ok == []


def test_wrong_number_is_flagged():
    problems, _ = check_claim("Built in 1930.", ["pd"], SRC, {})
    assert problems and "1930" in problems[0]
    assert check_claim("Built in 1929.", ["pd"], SRC, {})[0] == []


def test_no_excerpt_needs_evidence_and_unknown_source():
    problems, notes = check_claim("Built in 1929.", ["nom", "nope"], SRC, {})
    assert notes == ["needs_evidence"] and problems == ["unknown source nope"]


def test_tulsa_v2_has_no_copying_or_unknown_sources():
    res = check_area(ROOT / "content/tulsa")
    assert len(res) > 100
    bad = [(r["place"], r["claim"], r["problems"]) for r in res if r["problems"]]
    assert bad == []


def test_okc_clinton_passes_fact_check():
    res = check_area(ROOT / "content/okc-clinton")
    assert len(res) > 100
    bad = [(r["place"], r["claim"], r["problems"]) for r in res if r["problems"]]
    assert bad == []


def test_cached_nomination_text_is_used_and_protected(tmp_path):
    import json
    (tmp_path / ".cache").mkdir()
    (tmp_path / ".cache" / "nom.txt").write_text("The depot was built in 1907 by the railroad company for the town.")
    (tmp_path / "sources.json").write_text(json.dumps({"sources": [
        {"id": "nom", "license": "Facts only", "kind": "nomination", "url": "x"}]}))
    (tmp_path / "stories.json").write_text(json.dumps({"stories": [{"name": "Depot", "claims": [
        ["D", "It went up in 1907.", ["nom"], ""],
        ["D", "It went up in 1908.", ["nom"], ""],
        ["C", "It was built in 1907 by the railroad company.", ["nom"], ""]]}]}))
    res = check_area(tmp_path)
    assert res[0]["problems"] == [] and "needs_evidence" not in res[0]["notes"]
    assert "1908" in res[1]["problems"][0]
    assert any("copies" in p for p in res[2]["problems"])
