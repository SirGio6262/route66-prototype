"""Fetch the text of nomination forms cited by an area into <area>/.cache/ for pipeline.fact_check.

The cache is not committed: nomination wording belongs to non-federal preparers and must not be
quoted. It is used only to check numbers and to catch copied wording.

    python3 -m pipeline.fetch_sources content/okc-clinton

Needs network access to npgallery.nps.gov and the pdfplumber package.
"""
import io, json, sys, urllib.request
from pathlib import Path


def pdf_text(data):
    import pdfplumber
    with pdfplumber.open(io.BytesIO(data)) as pdf:
        return "\n".join(page.extract_text() or "" for page in pdf.pages)


def fetch_area(area_dir):
    area_dir = Path(area_dir)
    src_dir = area_dir / "v2" if (area_dir / "v2").is_dir() else area_dir
    sources = json.loads((src_dir / "sources.json").read_text())["sources"]
    cache = area_dir / ".cache"
    cache.mkdir(exist_ok=True)
    for s in sources:
        if s.get("kind") != "nomination" or (cache / f"{s['id']}.txt").exists():
            continue
        req = urllib.request.Request(s["url"], headers={"User-Agent": "Mozilla/5.0"})
        try:
            data = urllib.request.urlopen(req, timeout=120).read()
            text = pdf_text(data)
        except Exception as e:  # keep going; fact_check reports the claim as needs_evidence
            print("skip", s["id"], e)
            continue
        if len(text.strip()) < 500:
            print("skip", s["id"], "no usable text layer")
            continue
        (cache / f"{s['id']}.txt").write_text(text)
        print("cached", s["id"], len(text), "chars")


if __name__ == "__main__":
    fetch_area(sys.argv[1])
