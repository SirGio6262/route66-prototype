import json, sys, pathlib
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from pipeline.hand_drafts import check_area, build_scripts

def test_tulsa_drafts_pass_source_check(tmp_path):
    for f in ("sources.json", "stories.json"):
        (tmp_path / f).write_text((ROOT / "content/tulsa" / f).read_text())
    res = check_area(tmp_path)
    assert len(res["results"]) >= 20
    for r in res["results"]:
        for tier, v in r["tiers"].items():
            assert v["status"] == "auto_checked", (r["name"], tier, v["problems"])
            assert r["review_state"] == "unreviewed"

def test_tiers_are_nested():
    story = {"claims": [["D", "It was built in 1929.", ["s"]], ["C", "It has a red roof.", ["s"]], ["A", "It closed in 1980.", ["s"]]]}
    out = build_scripts(story, {"s": "It was built in 1929. It has a red roof. It closed in 1980."})
    assert [len(out[t][0]["claims"]) for t in ("drive_by", "context", "archive")] == [1, 2, 3]

def test_invented_year_is_flagged():
    story = {"claims": [["D", "It was built in 1930.", ["s"]]]}
    script, problems = build_scripts(story, {"s": "It was built in 1929."})["drive_by"]
    assert script["status"] == "flagged" and problems

def test_review_sheet_round_trip(tmp_path):
    from openpyxl import load_workbook
    from pipeline.review_sheet import build_sheet, import_sheet
    checked = json.loads((ROOT / "content/tulsa/checked.json").read_text())
    f = tmp_path / "r.xlsx"
    build_sheet(checked, f)
    wb = load_workbook(f); ws = wb["Stories"]
    ws["I2"], ws["J2"], ws["K2"] = "approve", "Keith", ""
    ws["I3"], ws["J3"], ws["K3"] = "fix", "Keith", "wrong year"
    ws["I4"] = "reject"                      # no name: ignored
    wb.save(f)
    got = import_sheet(f)
    ids = [r["place_id"] for r in checked["results"]]
    assert got == {ids[0]: {"decision": "approved", "reviewer": "Keith", "note": ""},
                   ids[1]: {"decision": "needs_fix", "reviewer": "Keith", "note": "wrong year"}}

def test_review_sheet_reads_csv_export(tmp_path):
    from pipeline.review_sheet import import_sheet, COLS
    f = tmp_path / "Stories.csv"
    import csv
    with open(f, "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(COLS + ["place_id (do not edit)"])
        w.writerow(["1", "X"] + [""] * 6 + ["Reject", "Keith", "weak sources", "wd:Q1"])
    assert import_sheet(f) == {"wd:Q1": {"decision": "rejected", "reviewer": "Keith", "note": "weak sources"}}
