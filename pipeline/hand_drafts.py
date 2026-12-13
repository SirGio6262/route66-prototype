"""Check hand-written story drafts (content/<area>/stories.json) against their source excerpts.

Each claim is tagged D (Drive-By), C (added for Context) or A (added for Archive).
Context plays D+C and Archive plays D+C+A, so a fact checked once is checked in every tier.
The source id "record" means the place's own catalog record from data/oklahoma_places.json.

    python3 -m pipeline.hand_drafts content/tulsa      # writes content/tulsa/checked.json
"""
import json, sys
from pathlib import Path

from pipeline.content import auto_check

ROOT = Path(__file__).resolve().parent.parent
TIER_TAGS = {"drive_by": ("D",), "context": ("D", "C"), "archive": ("D", "C", "A")}


def record_text(place):
    """Serialize a catalog record the same way the demo builder does, so 'record' claims check against it."""
    if place.get("green_book"):
        fields = (("name", "Name"), ("description", "Function"), ("address", "Address"),
                  ("city", "City"), ("dates_of_operation", "Years of operation"))
        return " ".join(f"{lab}: {place[k]}." for k, lab in fields if place.get(k)) + \
            " Listed in the Green Book (NPS Green Book sites layer)."
    return f'{place["name"]}. {place.get("description") or ""}. National Register of Historic Places reference number {place.get("nrhp_ref")}.'


def build_scripts(story, source_texts):
    """Returns {tier: (script, problems)} for one story."""
    out = {}
    for tier, tags in TIER_TAGS.items():
        claims = [{"text": t, "source_ids": ids} for tag, t, ids in story["claims"] if tag in tags]
        script = {"text": " ".join(c["text"] for c in claims), "claims": claims, "status": "draft"}
        out[tier] = auto_check(script, tier, source_texts)
    return out


def check_area(area_dir):
    area_dir = Path(area_dir)
    sources = {s["id"]: s for s in json.loads((area_dir / "sources.json").read_text())["sources"]}
    stories = json.loads((area_dir / "stories.json").read_text())
    places = {p["id"]: p for p in json.loads((ROOT / "data/oklahoma_places.json").read_text())["places"]}
    results = []
    for st in stories["stories"]:
        place = places[st["place_id"]]
        texts = {sid: s["excerpt"] for sid, s in sources.items()}
        texts["record"] = record_text(place)
        tiers = {}
        for tier, (script, problems) in build_scripts(st, texts).items():
            tiers[tier] = {"text": script["text"], "status": script["status"], "problems": problems,
                           "words": len(script["text"].split()),
                           "claims": [{"text": c["text"], "source_ids": c["source_ids"],
                                       "supported_by": c["support"]["supported_by"]} for c in script["claims"]]}
        results.append({"place_id": st["place_id"], "name": st["name"], "review_state": "unreviewed",
                        "note": stories.get("reviewer_notes", {}).get(st["place_id"], ""),
                        "record": texts["record"], "tiers": tiers})
    used = sorted({sid for st in stories["stories"] for _, _, ids in st["claims"] for sid in ids if sid != "record"})
    out = {"area": area_dir.name, "author": stories.get("author"), "results": results,
           "sources": [sources[s] for s in used]}
    (area_dir / "checked.json").write_text(json.dumps(out, indent=1, ensure_ascii=False))
    return out


if __name__ == "__main__":
    res = check_area(sys.argv[1] if len(sys.argv) > 1 else ROOT / "content/tulsa")
    bad = [(r["name"], t, p) for r in res["results"] for t, v in r["tiers"].items() for p in v["problems"]]
    print(f'{len(res["results"])} places, {3 * len(res["results"]) - len({(n, t) for n, t, _ in bad})} of '
          f'{3 * len(res["results"])} scripts pass, {len(res["sources"])} sources')
    for b in bad:
        print("  FLAG", *b)
