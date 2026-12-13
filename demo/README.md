# Route 66 drive demo (web)
Published: https://claude.ai/artifact/A6s8ZEygGa7xbBBoW8uNGJ (page = route66-drive.html, data = data.json)

Rebuild data: `python3 demo/build_data.py`. It uses `route_simplified.json` (committed). To rebuild the route itself, fetch the NPS corridor to `demo/corridor.json`, run `python3 route2.py` from `demo/` (writes `route_raw.json`, 626 km), then `build_data.py`.

Stories: places with a hand-written draft in `content/<area>/stories.json` use it (checked by `pipeline.hand_drafts`); all other places get templated stubs from catalog fields, checked with `pipeline.content.auto_check`. Nothing is approved.

Scheduling: the page ports `pipeline/tiers.py` 1:1 (`choose_tier`, `RouteScheduler`, thresholds come from data.json). Demo-only addition: jumping along the route does not count the skipped road as missed.

Known limits: the route line runs about 1.3 km south of Greenwood, and 32 downtown and Greenwood places project onto the same route point, so at 60 mph only a few of them play; the rest wait in the "on this drive" list.
