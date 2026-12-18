# Route 66 drive demo (web)
Published: https://claude.ai/artifact/A6s8ZEygGa7xbBBoW8uNGJ (page = route66-drive.html, data = data.json)

Rebuild data: `python3 demo/build_data.py`. It reads the road lines from `data/route66_ok_alignments.geojson` (built by `geo/build_alignments.py`, see `geo/README.md`) and makes two drive paths: "Later alignment" (main line, 618 km) and "1926 alignment where known" (main line with the six dated 1926 alignments spliced in, 666 km). Each place carries its position along and offset from both paths; the page has a selector to switch.

Stories: places with a hand-written draft in `content/<area>/stories.json` use it (checked by `pipeline.hand_drafts`); all other places get templated stubs from catalog fields, checked with `pipeline.content.auto_check`. Nothing is approved.

Scheduling: the page ports `pipeline/tiers.py` 1:1 (`choose_tier`, `RouteScheduler`, thresholds come from data.json). Demo-only addition: jumping along the route does not count the skipped road as missed.

Known limits:
- On the later alignment, Tulsa's 11th Street (US 66 from 1932 to 1959) is 1.3-1.6 km south of downtown and Greenwood. That is where the road was. 30 downtown and Greenwood places are closest to the same bend of 11th Street, so at 60 mph only a few play. On the 1926 path (2nd Street and Admiral Place, 1926-1932) Greenwood is about 0.6 km off the road and no more than 7 places share one point. Route 66 never ran through Greenwood on any alignment.
- Other alignments are drawn as thin dashed lines near the car.
