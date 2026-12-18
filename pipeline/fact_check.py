"""Fact-level check for rewritten stories (content/<area>/v2/).

The older check in hand_drafts.py passes a claim when it shares words with its source excerpt,
which rewards copying. This one checks the opposite things:

1. Copying: no claim may share a run of COPY_RUN or more words with any excerpt we may not copy
   (Wikipedia, OHS, or any source whose license is not public domain).
2. Facts: every number in a claim must appear in the excerpt of at least one cited source,
   when a cited source has an excerpt. Claims whose sources have no stored excerpt are reported
   as "needs_evidence" so a reviewer knows they were checked by hand, not by this script.
3. Citations: every source id must exist in v2/sources.json (or be "record").

Nomination forms have no stored excerpt, because their wording belongs to non-federal preparers.
If `pipeline.fetch_sources` has put their text in <area>/.cache/<source id>.txt (not committed),
that text is used for check 2 and is also protected for check 1. Without the cache those claims
are reported as "needs_evidence", as before.

An area keeps its files in <area>/v2/ (Tulsa, which has an older draft set) or directly in <area>/.

    python3 -m pipeline.fact_check content/tulsa
    python3 -m pipeline.fact_check content/okc-clinton
"""
import json, re, sys
from pathlib import Path

COPY_RUN = 6
NUM = re.compile(r"\d[\d,]*(?:\.\d+)?")


# Proper names that any wording must repeat; each counts as one word.
NAMES = ("national register of historic places", "national historic landmark", "united states")


def words(text):
    t = text.lower()
    for n in NAMES:
        t = t.replace(n, n.replace(" ", "_"))
    return re.findall(r"[a-z0-9'_]+", t)


def longest_shared_run(a, b):
    """Length of the longest run of identical consecutive words shared by texts a and b."""
    wa, wb = words(a), words(b)
    best, prev = 0, [0] * (len(wb) + 1)
    for x in wa:
        cur = [0] * (len(wb) + 1)
        for j, y in enumerate(wb):
            if x == y:
                cur[j + 1] = prev[j] + 1
                best = max(best, cur[j + 1])
        prev = cur
    return best


def numbers(text):
    return {n.replace(",", "") for n in NUM.findall(text)}


def is_public_domain(source):
    return "public domain" in source.get("license", "").lower()


def check_claim(text, source_ids, sources, protected, cached=None):
    cached = cached or {}
    problems, notes = [], []
    for sid in source_ids:
        if sid != "record" and sid not in sources:
            problems.append(f"unknown source {sid}")
    for pid, excerpt in protected.items():
        run = longest_shared_run(text, excerpt)
        if run >= COPY_RUN:
            problems.append(f"copies {run} words in a row from {pid}")
    excerpts = [sources[s].get("excerpt") or cached.get(s, "") for s in source_ids if s in sources]
    excerpts = [e for e in excerpts if e]
    if excerpts:
        missing = numbers(text) - set().union(*(numbers(e) for e in excerpts))
        if missing:
            problems.append(f"numbers not in cited excerpts: {sorted(missing)}")
    else:
        notes.append("needs_evidence")
    return problems, notes


def load_cache(area_dir, sources):
    """Text of non-public-domain sources fetched by pipeline.fetch_sources, keyed by source id."""
    cache = Path(area_dir) / ".cache"
    return {sid: (cache / f"{sid}.txt").read_text() for sid in sources
            if (cache / f"{sid}.txt").exists()}


def check_area(area_dir):
    area_dir = Path(area_dir)
    v2 = area_dir / "v2" if (area_dir / "v2").is_dir() else area_dir
    sources = {s["id"]: s for s in json.loads((v2 / "sources.json").read_text())["sources"]}
    old_path = area_dir / "sources.json"
    old = {} if v2 == area_dir or not old_path.exists() else \
        {s["id"]: s for s in json.loads(old_path.read_text())["sources"]}
    protected = {sid: s["excerpt"] for sid, s in old.items() if not is_public_domain(s) and s.get("excerpt")}
    cached = {sid: t for sid, t in load_cache(area_dir, sources).items() if not is_public_domain(sources[sid])}
    protected.update(cached)
    stories = json.loads((v2 / "stories.json").read_text())["stories"]
    out = []
    for st in stories:
        for i, (tier, text, ids, flag) in enumerate(st["claims"]):
            kept = flag.startswith("kept")
            problems, notes = check_claim(text, ids, sources, {} if kept else protected, cached)
            out.append({"place": st["name"], "claim": i, "tier": tier, "text": text,
                        "problems": problems, "notes": notes + ([flag] if flag else [])})
    return out


if __name__ == "__main__":
    res = check_area(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent / "content/tulsa")
    bad = [r for r in res if r["problems"]]
    hand = sum("needs_evidence" in r["notes"] for r in res)
    print(f"{len(res)} claims, {len(bad)} flagged, {hand} checked by hand (no stored excerpt)")
    for r in bad:
        print("  FLAG", r["place"], r["claim"], "; ".join(r["problems"]))
