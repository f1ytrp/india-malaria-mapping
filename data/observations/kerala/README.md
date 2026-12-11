# Kerala observations, 2024

KER-DATA and KER-MAP are complete (user approval, 14 November 2026).
The shared atlas includes these four layers as a group directly below Kerala's
malaria group. The atlas has 86 layers. This group is off by default and allows
one visible layer at a time. Its paths are relative to the saved project.

Open `kerala_2024.qlr` with **Layer > Add from Layer Definition File** in QGIS.
Keep `districts_2024.json` beside it. The `.json` file contains GeoJSON and is
tracked normally; the repository ignores new files with a `.geojson` suffix.
The group is off by default. Turn it on, then choose one of its four layers:

- Confirmed dengue: reported case count.
- Chikungunya: reported case count.
- Confirmed dengue: reported cases per 100,000 people.
- Chikungunya: reported cases per 100,000 people.

Use the existing NCVBDC Kerala malaria layers from MAL-MAP. This QLR adds no
malaria layer. Each layer name shows the year, disease, measure and population
source where needed. Grey means missing. White means a reported zero.
The colours use fixed classes for each measure. Do not compare colours between
diseases. These are district observation maps, not suitability models or precise
case locations.

## Source and checks

Original: `docs/reports/IDSP-Annual-Data-2024.pdf`, saved 7 November 2026
(user record). SHA-256:
`cfccec0cb19f473d3678e045cdbdf4ca61830b9cadadc9f3e82d57caf14e1c92`.

The original PDF and draft CSV are unchanged. All 18 PDF pages were extracted
separately. The approval stamp prints a page number on each page. These printed
numbers equal the PDF indices. Page 1 is the approval; page 2 gives annual state
totals; pages 3-16 give the 14 districts; pages 17-18 give monthly state tables.

All 84 case/death cells in
`data/retrieval-2026-11-06/kerala_2024_district_counts.csv` match the PDF.
The checked derivative adds the 28 probable dengue case/death cells. Confirmed
and probable dengue remain separate. Only confirmed dengue enters the maps.
The DHS category says `Confirmed`; it gives no detailed test method. Chikungunya
is named `Chikungunya` on district pages and `Con:CG` in the monthly header.

The annual district sums equal all eight printed case/death totals (four
categories). Exact source lines for every number are in
[source_evidence_2024.md](source_evidence_2024.md).
`source_unit_id` is blank because DHS prints no district id. `source_row` is the
printed disease serial number, not an invented spreadsheet row. The printed
district name and page locate each record.

## Population decision

Same-year district population is available and was checked. The denominator is
the NCVBDC **2024 malaria report** population, not a DHS population estimate.
All 14 district populations and the printed state sum match the existing S02
table and PDF page index 5. The source header says `POP. IN (000'S)`.
`population_2024.csv` retains these thousands and also gives persons. The builder
multiplies thousands by 1,000, then uses:

`reported cases / population in persons * 100,000`

This is a surveillance population estimate. The maps identify its source.
The DHS observation rows keep population blank because DHS does not report it
in these tables. Census 2011 boundary attributes and `All Diseases.xlsx` are not
used for rates. No denominator was imputed. Missing cases or population give a
null rate, never zero.

The local boundary file has a mixed vintage. Its 14 Kerala districts match the
source 1:1. Trivandrum maps to Thiruvananthapuram; Kasaragode maps to Kasaragod.
All other names differ only in case. `crosswalk_2024.csv` records these rules and
the `objectid` keys. Both join directions were checked. No case was split or
left unallocated.

## Open source issue

Malaria differs between the DHS annual table, its monthly table and NCVBDC.
The exact printed lines and headers are quoted in
[source_evidence_2024.md](source_evidence_2024.md). The district comparisons are
in `malaria_source_comparison_2024.csv`. The reason is not established. No case
was moved or replaced. The annual observation table uses the annual DHS rows;
the monthly total remains a separate source comparison. Existing NCVBDC malaria
maps remain unchanged. This issue does not affect the matched annual and monthly
dengue/chikungunya totals.

## Files and commands

| File | Purpose |
| --- | --- |
| `district_counts_2024.csv` | Checked district cases/deaths, both dengue categories and source locators. |
| `observations_2024.csv` | S02 schema plus a `deaths` field: 56 district observations and four printed state totals. Blank means not reported. |
| `draft_comparison_2024.csv` | All 84 original cells with draft value, PDF value and exact source line. |
| `page_checks_2024.csv` | Review record for all 18 pages, printed locators and per-page text hashes. The monthly malaria difference is visible. |
| `crosswalk_2024.csv` | Explicit 14-district join. |
| `population_2024.csv` | Separate checked NCVBDC denominator and source hash. |
| `malaria_source_comparison_2024.csv` | Source differences, retained at district and state level. |
| `source_evidence_2024.md` | Exact one-page extraction lines and source hashes. |
| `manifest_2024.json` | Input hashes, definitions, totals, boundary and population decision. |
| `districts_2024.json` | GeoJSON polygons, checked count/rate values and provenance. No probable dengue map field. |
| `kerala_2024.qlr` | Four QGIS layers, relative data paths, legends, notes and tooltips. |
| `layer_notes_2024.json` | Layer definitions and limits for Lane A. |
| `layer_checks_2024.csv` | Four PASS records for mapped cases, joins, populations and rate formulas. |

From the repository root:

```bash
/usr/bin/python -I scripts/observations/kerala_data.py --check
/usr/bin/python -I scripts/observations/observations.py data/observations/kerala/observations_2024.csv
/usr/bin/python -I scripts/observations/kerala_layers.py --check
/usr/bin/python -I scripts/observations/kerala_checks.py
```

The checks write no existing output. The layer check imports the saved QLR and
reopens a temporary QGIS project. It also checks every district value and
geometry. The regression checks reject altered/null counts, district swaps,
duplicate polygons, changed geometry, wrong rates and a changed source hash.
A synthetic QGIS fixture checks that missing, zero and positive counts get
different rules and colours. A copied QLR and GeoJSON open from a new folder.

For a rebuild, pass a fresh `--output-dir` to `kerala_data.py`, then the same
directory to `kerala_layers.py`. Both retain different existing output bytes.
The QLR build requires a new filename; use `--check` for an existing QLR.
`kerala_layers.py --check --preview-dir /tmp/kerala-preview` can render all four
layers without opening a desktop window. Its Qt settings apply to that process
only.

The shared atlas builder imports this QLR group below Kerala malaria. Keep this
directory at its relative location when moving the atlas. A live desktop review
remains for the user. Kerala 2025 is outside this slice. No agency or author was
contacted. The user approved the KER-DATA/KER-MAP commit on 14 November 2026.
