# Tulsa sources: licensing and re-sourcing

Status on 2026-12-18. This folder does not change `stories.json` or the review sheet Keith is working in.

## What was checked

202 of the 239 Tulsa claims cite Wikipedia (185, CC BY-SA 4.0) or the Oklahoma Historical Society encyclopedia (17, all rights reserved). The other 37 cite NPS pages (public domain) or the NPS Green Book records and need nothing.

For each of the 202, `claim_sources.json` records whether a replacement source states it. Replacement sources:

- NRHP nomination forms on NPGallery (`https://npgallery.nps.gov/NRHP/GetAsset/NRHP/<ref>_text`), read from their PDF text layer. 21 of 24 forms had a usable text layer.
- NRIS record data on NPGallery (listing year, style, significant dates).
- U.S. Department of Justice, "Review and Evaluation: Tulsa Race Massacre" (January 2025), for Greenwood and the Convention Hall detentions. A federal work, public domain.

## Coverage

| Status | Claims | Meaning |
|---|---|---|
| Y | 77 | replacement states it |
| E | 37 | replacement supports it after a small edit |
| U | 26 | scan without text layer (Casa Loma, Blue Dome, Pythian, Holy Family); needs OCR or a manual read |
| N | 57 | not in the replacement; mostly events after the nomination date, alumni, films, renovations |
| X | 5 | replacement contradicts the draft |

114 of 202 (56%) can move to a new source now. If the 26 scans read as well as the other forms, the expected total is about 130 to 135.

## Contradictions for Keith

- Circle Cinema: the 2002 nomination says the premiere film on 15 July 1928 was "Across the Atlantic". The draft (from Wikipedia) says "Across the Pacific".
- Mid-Continent Tower: the 1978 nomination calls the Cosden Building fifteen stories, not 16, and credits a Kansas City firm, not Henry F. Hoit alone.
- Riverside Studio: the nomination describes four Olinka Hrdy murals in the recital hall, not nine.
- Creek Council Oak: the 1975 nomination calls the Creek arrival a "voluntary migration". The draft says the Creeks were forced out, which is correct; that claim needs a different source.
- Spelling: Mount Zion nomination has "R. A. Whittaker" (draft: Whitaker); Cain's nomination has "Larry Schaeffer" (draft: Shaeffer).
- Will Rogers High School: the "one of the best examples of Art Deco high school architecture" line comes from a consultant-written nomination, so "The National Park Service has stated" is a misattribution.

## Who wrote the nominations

None of the 21 readable forms was written by federal staff. Preparers were Oklahoma SHPO and University of Oklahoma staff (state), the Tulsa Historic Preservation Office (city), the Oklahoma Historical Society, private consultants, and one owner (AMOCO Properties). Their facts are free to use. Their wording is not safe to copy until a lawyer confirms its status. See `preparers` in `claim_sources.json`.

## Wording, not only sources

185 Wikipedia-cited drafts were compared word by word with their excerpts. 148 share a run of 8 or more identical words, and 105 repeat more than 70% of their words in order. Many of those Wikipedia sentences were themselves copied from the nominations. Changing the citation does not fix this: the narration has to be rewritten in our own words, and `pipeline/hand_drafts.py`, which rewards word overlap, needs a fact-level check instead.
