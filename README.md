# Route 66 prototype (Oklahoma)

| Part | File | State |
|---|---|---|
| Place list | `pipeline/ingest.py` → `data/oklahoma_places.json` | 250 places within 1.5 km of the NPS corridor (218 NRHP from Wikidata, 32 Green Book sites from NPS); 136 within 300 m |
| Tier choice and "what's next on the road" | `pipeline/tiers.py` | Drive-By / Context / Archive by speed, parking and walking; only places ahead of you; missed places kept for later |
| Pack format | `pipeline/pack_schema.json` | Every claim must cite a source; status draft → auto_checked/flagged → approved/rejected |
| Content pipeline | `pipeline/content.py` | Draft from sources only (model plugged in), automated checks, review CSV for humans, pack builder that ships approved scripts only |
| Claim-to-source check | `pipeline/content.py` (`lexical_support`, `model_support`) | Each claim needs at least one cited source that contains its numbers, names and negations and ≥70% of its content words; an optional model judge must also say "supported" and quote the source verbatim. Failures flag the script with reasons for the reviewer |
| Route scheduler | `pipeline/tiers.py` (`RouteScheduler`) | Picks places by position along a known route, so places up to 6 km off the line are announced (as off the road); 20 s of silence between stories; visible places first, then written stories over catalog stubs; skipped places go to the "on this drive" list |
| Tulsa drafts | `content/tulsa/` | 27 places, 3 tiers each, written by hand from excerpts of NPS, Oklahoma Historical Society and Wikipedia pages (`sources.json`); `python3 -m pipeline.hand_drafts content/tulsa` checks every claim against its excerpt and writes `checked.json`. All unreviewed |
| Review sheet | `pipeline/review_sheet.py` | Excel sheet for reviewers without the codebase (approve / fix / reject per place); `--import` reads decisions back |
| Route lines | `geo/build_alignments.py` → `data/route66_ok_alignments.geojson` | Main line (618 km) plus six dated 1926 alignments, on Census TIGER road geometry, road choice from the NPS corridor; all sources public domain or facts only. See `geo/README.md` |
| Web demo | `demo/` | Simulated drive, see `demo/README.md` |
| Tests | `tests/` | 44 pass (`python3 -m pytest tests`) |

Limits of the check: the lexical test catches invented years, names and negations, but can pass a claim that rearranges true words into a false statement; the model judge and human review cover that.

Not built yet: real script drafting (needs an API key), audio, the iOS/CarPlay app, six more dated alignments (see `geo/README.md`).

Oklahoma filter: along the corridor the state lines are 37° N (Kansas) and the 100th meridian (Texas); the panhandle is north of Route 66.
