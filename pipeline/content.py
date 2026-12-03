"""Content pipeline skeleton: draft -> automated check -> human review -> pack.

Verification rules (from the plan):
  * a script may only state what its cited sources say; every claim cites >= 1 source id
  * nothing plays unless a named human reviewer set status "approved"
The drafting model is injected (`llm` callable) so no provider or key is hard-wired here.
"""
import csv, json, re
from pathlib import Path

import jsonschema

HERE = Path(__file__).resolve().parent
SCHEMA = json.loads((HERE / "pack_schema.json").read_text())

# Spoken length limits (words). ~150 wpm narration: drive-by ~25 s, context ~1 min, archive ~4 min.
MAX_WORDS = {"drive_by": 65, "context": 150, "archive": 600}

DRAFT_INSTRUCTIONS = """Write a {tier} narration script about "{name}".
Use ONLY the numbered sources below. Do not add any fact that is not in them.
Return JSON: {{"text": "...", "claims": [{{"text": "<one factual sentence from text>", "source_ids": ["<id>"]}}]}}
Every sentence of text that states a fact must appear as a claim with at least one source id.
Maximum {max_words} words.

SOURCES:
{sources}"""


def draft(place, tier, source_texts, llm):
    """source_texts: {source_id: text}. llm: callable(prompt) -> JSON string."""
    prompt = DRAFT_INSTRUCTIONS.format(
        tier=tier.replace("_", "-"), name=place["name"], max_words=MAX_WORDS[tier],
        sources="\n\n".join(f"[{sid}] {txt}" for sid, txt in source_texts.items()))
    out = json.loads(llm(prompt))
    return {"text": out["text"], "claims": out["claims"], "status": "draft"}


def _sentences(text):
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+", text) if s.strip()]


STOPWORDS = set("""a an the and or but of in on at to for from by with as is was were be been being it its this that
these those he she they his her their there here which who whom whose what when where how than then also into onto
over under about after before during while has have had do does did not no""".split())
NEGATIONS = {"not", "never", "no", "none", "nor", "without"}
MIN_WORD_COVERAGE = 0.7   # share of a claim's content words that must occur in the cited source


def _norm_words(text):
    return re.findall(r"[a-z0-9]+", text.lower().replace("\u2019", "'"))


def _stem(w):
    for suf in ("ing", "ed", "es", "s"):
        if len(w) > len(suf) + 3 and w.endswith(suf):
            return w[: -len(suf)]
    return w


def lexical_support(claim, source_text):
    """Cheap, deterministic test that a source could support a claim. Returns list of problems ([] = passes).
    It catches invented numbers, names and negations; it cannot prove entailment (see model judge)."""
    problems = []
    src_words = _norm_words(source_text)
    src_stems = {_stem(w) for w in src_words}
    src_flat = " ".join(src_words)
    for n in re.findall(r"\d[\d,.]*\d|\d", claim):
        if n.replace(",", "") not in source_text.replace(",", ""):
            problems.append(f"number {n} not in source")
    for name in re.findall(r"\b[A-Z][A-Za-z'\-]+(?:\s+[A-Z][A-Za-z'\-]+)*", claim):
        name = " ".join(w for w in _norm_words(name) if w not in STOPWORDS)   # drops sentence-initial "The"
        if name and f" {name} " not in f" {src_flat} ":
            problems.append(f"name '{name}' not in source")
    cw = [w for w in _norm_words(claim) if w not in STOPWORDS and not w.isdigit()]
    if cw:
        cov = sum(_stem(w) in src_stems for w in cw) / len(cw)
        if cov < MIN_WORD_COVERAGE:
            problems.append(f"only {cov:.0%} of claim words in source")
    if (NEGATIONS & set(_norm_words(claim))) and not (NEGATIONS & set(src_words)):
        problems.append("claim has a negation the source lacks")
    return problems


def model_support(claim, source_text, judge):
    """judge: callable(claim, source_text) -> {"verdict": supported|unsupported|contradicted, "quote": str}.
    The quote must be copied verbatim from the source, so the judge cannot invent its own evidence."""
    r = judge(claim, source_text)
    if r.get("verdict") != "supported":
        return [f"judge: {r.get('verdict', 'no verdict')}"]
    q = (r.get("quote") or "").strip()
    if not q or " ".join(q.split()) not in " ".join(source_text.split()):
        return ["judge quote not found verbatim in source"]
    return []


def auto_check(script, tier, source_texts, judge=None):
    """source_texts: {source_id: retrieved text}. Returns (script, problems); status auto_checked or flagged.
    Each claim needs at least one cited source that passes the lexical test and, when a judge is given,
    the model test. Result per claim is stored in claim["support"] for reviewers."""
    problems = []
    words = len(script["text"].split())
    if words > MAX_WORDS[tier]:
        problems.append(f"too long: {words} words > {MAX_WORDS[tier]}")
    if not script["claims"]:
        problems.append("no claims")
    claim_text = " ".join(c["text"] for c in script["claims"])
    claims = []
    for c in script["claims"]:
        c = dict(c)
        if not c.get("source_ids"):
            problems.append(f"claim without source: {c['text'][:60]}")
        tried = {}
        for sid in c.get("source_ids", []):
            if sid not in source_texts:
                problems.append(f"unknown source id {sid}")
                continue
            why = lexical_support(c["text"], source_texts[sid])
            if not why and judge is not None:
                why = model_support(c["text"], source_texts[sid], judge)
            tried[sid] = why
        supporting = [sid for sid, why in tried.items() if not why]
        c["support"] = {"method": "lexical+model" if judge else "lexical", "supported_by": supporting,
                        "problems": {sid: why for sid, why in tried.items() if why}}
        if tried and not supporting:
            problems.append(f"no cited source supports: {c['text'][:60]} ({'; '.join(sum(tried.values(), []))})")
        claims.append(c)
    for s in _sentences(script["text"]):
        if not any(s.rstrip(".!?") in c["text"] or c["text"].rstrip(".!?") in s for c in script["claims"]):
            problems.append(f"sentence not covered by a claim: {s[:60]}")
    for n in set(re.findall(r"\b\d[\d,]*\b", script["text"])):
        if n not in claim_text:
            problems.append(f"number {n} not in any claim")
    status = "flagged" if problems else "auto_checked"
    return {**script, "claims": claims, "status": status}, problems


def export_review_queue(scripts, path):
    """scripts: {(place_id, tier): script}. Writes auto_checked scripts for human reviewers."""
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["place_id", "tier", "text", "claims_with_sources", "decision", "reviewer", "note"])
        for (pid, tier), s in sorted(scripts.items()):
            if s["status"] == "auto_checked":
                claims = " | ".join(f"{c['text']} {c['source_ids']} [{c.get('support', {}).get('method', 'unchecked')}]"
                                    for c in s["claims"])
                w.writerow([pid, tier, s["text"], claims, "", "", ""])


def import_review_decisions(scripts, path):
    """Reviewer fills decision = approved|rejected and their name. Rows without a reviewer are ignored."""
    with open(path, newline="") as f:
        for row in csv.DictReader(f):
            key = (row["place_id"], row["tier"])
            d = row["decision"].strip().lower()
            if key in scripts and d in ("approved", "rejected") and row["reviewer"].strip():
                scripts[key] = {**scripts[key], "status": d, "reviewer": row["reviewer"].strip()}
    return scripts


def build_pack(places, scripts, sources, pack_id="us-ok-route66", version="0.1.0", region="US-OK"):
    """Only approved scripts ship; places with none are left out. Validates against pack_schema.json."""
    out_places = []
    for p in places:
        approved = {t: scripts[(p["id"], t)] for t in MAX_WORDS
                    if scripts.get((p["id"], t), {}).get("status") == "approved"}
        if approved:
            out_places.append({"id": p["id"], "name": p["name"], "lat": p["lat"], "lon": p["lon"],
                               "scripts": approved})
    used = {sid for p in out_places for s in p["scripts"].values() for c in s["claims"] for sid in c["source_ids"]}
    pack = {"pack_id": pack_id, "version": version, "region": region, "trust_tier": "reviewed",
            "alignments": [], "places": out_places, "sources": [s for s in sources if s["id"] in used]}
    jsonschema.validate(pack, SCHEMA)
    return pack
