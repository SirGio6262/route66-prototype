"""Review sheet for people outside the codebase: one row per place, all three tiers, sources with links,
and a Decision column (approve / fix / reject). Read the filled sheet back with import_sheet().

    python3 -m pipeline.review_sheet content/tulsa out.xlsx            # write the sheet
    python3 -m pipeline.review_sheet --import content/tulsa filled.xlsx  # print decisions as JSON
"""
import json, sys
from pathlib import Path

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.worksheet.datavalidation import DataValidation

DECISIONS = {"approve": "approved", "reject": "rejected", "fix": "needs_fix"}
COLS = ["#", "Place", "Drive-By (moving, ~15 s)", "Context adds (slow or stopped)", "Archive adds (parked or walking)",
        "Sources (numbers match [n] in the text)", "Check result", "Note from the writer",
        "Decision", "Your name", "What to fix / why"]
WIDTHS = [4, 22, 45, 55, 70, 60, 18, 40, 12, 14, 45]


def _numbered(claims, src_index):
    return " ".join(f'{c["text"]} [{",".join(str(src_index[s]) for s in c["source_ids"])}]' for c in claims)


def build_sheet(checked, path):
    wb = Workbook()
    ins = wb.active
    ins.title = "How to review"
    lines = [
        "Route 66 Tulsa stories: review sheet",
        "",
        "Each row on the Stories tab is one place. The app plays the Drive-By text while driving, adds the Context",
        "sentences when the car is slow or stopped, and adds the Archive sentences when parked or walking.",
        "Every sentence ends with [n]: the source numbers in the Sources column. Open the links and check that each",
        "sentence says only what the source says. Dates and numbers matter most.",
        "",
        "In the Decision column pick one:",
        "  approve  the whole story is accurate and fit to play",
        "  fix      something is wrong or unclear: say what in the last column",
        "  reject   the place should not have a story, or the sources are not good enough",
        "Put your name in 'Your name'. Rows without a name are ignored when the sheet is read back.",
        "",
        "These drafts were written from short excerpts of the listed pages and passed an automatic check that every",
        "number, name and most words of each sentence appear in the cited excerpt. That check cannot tell whether a",
        "sentence twists the source's meaning, so your read is the real check.",
        "Wikipedia is cited where no government page was found; where the writer saw sources disagree, the note says so.",
    ]
    for i, t in enumerate(lines, 1):
        ins.cell(row=i, column=1, value=t)
    ins["A1"].font = Font(bold=True, size=14)
    ins.column_dimensions["A"].width = 110

    ws = wb.create_sheet("Stories")
    ws.append(COLS)
    for c in ws[1]:
        c.font = Font(bold=True)
        c.fill = PatternFill("solid", fgColor="E8E2D0")
    for i, w in enumerate(WIDTHS):
        ws.column_dimensions[chr(65 + i)].width = w
    sources = {s["id"]: s for s in checked["sources"]}
    for n, r in enumerate(checked["results"], 1):
        t = r["tiers"]
        db, ctx, arc = t["drive_by"]["claims"], t["context"]["claims"], t["archive"]["claims"]
        used = []
        for c in arc:
            for s in c["source_ids"]:
                if s not in used:
                    used.append(s)
        idx = {s: i + 1 for i, s in enumerate(used)}

        def src_line(s):
            if s == "record":
                return f"[{idx[s]}] NPS Route 66 Green Book sites layer, record for this place: {r['record']}"
            x = sources[s]
            return f'[{idx[s]}] {x["publisher"]}: {x["title"]}. {x["url"]}'
        status = "passed" if all(v["status"] == "auto_checked" for v in t.values()) else \
            "flagged: " + "; ".join(p for v in t.values() for p in v["problems"])
        ws.append([n, r["name"], _numbered(db, idx), _numbered(ctx[len(db):], idx) or "(same as Drive-By)",
                   _numbered(arc[len(ctx):], idx) or "(same as Context)", "\n".join(src_line(s) for s in used),
                   status, r["note"], "", "", ""])
        ws.cell(row=n + 1, column=12, value=r["place_id"])
    ws.cell(row=1, column=12, value="place_id (do not edit)")
    ws.column_dimensions["L"].width = 18
    for row in ws.iter_rows(min_row=2):
        for c in row:
            c.alignment = Alignment(wrap_text=True, vertical="top")
    dv = DataValidation(type="list", formula1='"approve,fix,reject"', allow_blank=True)
    ws.add_data_validation(dv)
    dv.add(f"I2:I{len(checked['results']) + 1}")
    for c in ws["I"][1:]:
        c.fill = PatternFill("solid", fgColor="FFF3D6")
    ws.freeze_panes = "C2"

    src = wb.create_sheet("Sources")
    src.append(["Source id", "Publisher", "Title", "Link (click to open)", "License"])
    for c in src[1]:
        c.font = Font(bold=True)
    for x in checked["sources"]:
        src.append([x["id"], x["publisher"], x["title"], x["url"], x["license"]])
        cell = src.cell(row=src.max_row, column=4)
        cell.hyperlink = x["url"]
        cell.font = Font(color="1155CC", underline="single")
    for col, w in zip("ABCDE", (18, 40, 40, 70, 30)):
        src.column_dimensions[col].width = w
    wb.save(path)


def _rows(path):
    """Rows of the Stories tab from an .xlsx (also a Google Sheets 'Download as .xlsx') or a .csv export of that tab."""
    if str(path).lower().endswith(".csv"):
        import csv
        with open(path, newline="", encoding="utf-8-sig") as f:
            return list(csv.reader(f))
    ws = load_workbook(path)["Stories"]
    return [[c for c in r] for r in ws.iter_rows(values_only=True)]


def import_sheet(path):
    """Returns {place_id: {"decision": approved|rejected|needs_fix, "reviewer": str, "note": str}}."""
    rows = _rows(path)
    head = [h for h in rows[0]]
    col = {name: head.index(name) for name in ("Decision", "Your name", "What to fix / why", "place_id (do not edit)")}
    out = {}
    for row in rows[1:]:
        if len(row) <= col["place_id (do not edit)"]:
            continue
        d = (row[col["Decision"]] or "").strip().lower()
        who = (row[col["Your name"]] or "").strip()
        if d in DECISIONS and who:
            out[row[col["place_id (do not edit)"]]] = {"decision": DECISIONS[d], "reviewer": who,
                                                       "note": (row[col["What to fix / why"]] or "").strip()}
    return out


if __name__ == "__main__":
    if sys.argv[1] == "--import":
        print(json.dumps(import_sheet(sys.argv[3]), indent=1))
    else:
        build_sheet(json.loads((Path(sys.argv[1]) / "checked.json").read_text()), sys.argv[2])
        print("wrote", sys.argv[2])
