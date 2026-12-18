# Route 66 alignments, Oklahoma

`python3 geo/build_alignments.py` writes `data/route66_ok_alignments.geojson` (about 1 minute; needs `pip install pyshp shapely`; downloads about 20 MB into `geo/cache/` on first run).

## Sources and licenses

| Source | Used for | License |
|---|---|---|
| NPS Route 66 Corridor Preservation Program, generalized corridor (ArcGIS feature service) | Which roads are Route 66. In Oklahoma it holds 285 undated line pieces covering the main line and many older alignments | U.S. government work, public domain |
| U.S. Census TIGER/Line 2025 all-roads, 14 counties | Line geometry (road centerlines) | U.S. government work, public domain |
| NPS "Oklahoma Road Segments" page | Years: Ribbon Road 1926-1937, El Reno cut-off 1934, Sapulpa/Stroud/Arcadia segments | Public domain |
| Wikipedia, U.S. Route 66 in Oklahoma | Years and street names for Tulsa 1926-1932 and Beckham County 1926 roads | CC BY-SA 4.0; only facts used, no text copied |
| Visit OKC, Route 66 alignments | Oklahoma City streets and years | Copyrighted page; only facts used |
| theroute-66.com, Kansas line to Vinita | Ribbon Road ends at Miami and Afton | Copyrighted page; only facts used |

Facts (a road's location and the years it carried US 66) are not copyrightable, so the copyrighted pages are cited, not reproduced.

Not used: ODOT's "Route 66 Historic Alignments" layer (ArcGIS item ed838af735da4f03ab820b190e2844bf, all known Oklahoma alignments). Its license field says "Authorized reference use only", so it needs ODOT's written permission before it can go into a commercial product. ODOT's Google Earth KMZ on oklahoma.gov carries only "Copyright State of Oklahoma". OpenStreetMap was not used: its ODbL share-alike terms would apply to the derived route database.

## Method

1. Graph on the NPS corridor pieces. Corridor stretches that sit on an interstate (TIGER MTFCC S1100) cost 6 times their length, so the old two-lane road wins wherever the corridor still has it.
2. Main line: shortest path through the waypoints in `alignments_ok.json` (Tulsa 11th St, OKC Kelley/Lincoln/23rd/May, El Reno cut-off, the post-1928 Beckham County road, and so on).
3. Each line is moved onto TIGER centerlines: shortest path over TIGER segments within 60 m of it, cost growing with offset. Where no TIGER road matches (removed bridges, abandoned roadbed), the NPS line is kept; `geometry_km` in each feature says how much is which (main: 596 km TIGER, 20 km NPS, 2 km joins).
4. Bypassed alignments: rural ones follow the NPS corridor through their waypoints and are matched to TIGER the same way; city ones (Tulsa, Oklahoma City) are routed on TIGER through the street intersections the sources name.

## What is in the file

| id | Years | km |
|---|---|---|
| ok-main | later alignment, varies by segment | 618 |
| ok-1926-miami-ribbon | 1926-1937 | 11 |
| ok-1926-afton-ribbon | 1926-1937 | 5 |
| ok-1926-tulsa-admiral | 1926-1932 | 14 |
| ok-1926-okc-classen | 1926-1930 | 5 |
| ok-1926-calumet-geary-bridgeport | 1926-1934 | 43 |
| ok-1926-beckham-section-roads | 1926-about 1928 | 81 |

Known gaps (listed in `metadata.not_yet_built`): West Sapulpa-Bristow 1926-1952, Stroud Ozark Trails 1926-1930, Arcadia 1926-1952, OKC Western Ave and Britton Rd beltline, Commerce and Quapaw, Tulsa Skelly Drive. The NPS corridor has geometry for most of them; what is missing is a source that ties a specific piece to its years.

The main line still uses I-40 or runs within 30 m of it for about 28 km, mostly between Canute and Sayre, where the corridor has no separate old road.
