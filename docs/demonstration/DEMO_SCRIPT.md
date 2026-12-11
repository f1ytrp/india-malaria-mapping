# Malaria demonstration: short script (REL-02)

About 12 minutes, then questions. Project: `maps/interactive/india-mosquito-atlas.qgz` (one project; section 4 is its top group, the whole country); open it in desktop QGIS 4.2 or later. Status table: [STATUS.md](STATUS.md). Every number below is copied from the file named next to it.

**Goal of the meeting.** Explain one case map, one rate map, the national map and one model map, and say plainly what the models can and cannot show.

## Before the meeting (10 minutes)

1. Pull `main` and open `maps/interactive/india-mosquito-atlas.qgz`. It opens on the whole of India, **2025 API**. Every other group is off; turn on "New states - malaria observations" for the state case maps.
2. The five V2 hold-out states (Maharashtra, Karnataka, Kerala, Odisha, Chhattisgarh) now show 2022-2025 (release A). If a project ever opens blank, right-click a layer and choose *Zoom to Layer(s)*.
3. Keep these files open in a second window: [STATUS.md](STATUS.md), `docs/planning/checks/b9_2026-11-30/RUN_NOTES.md`, `docs/planning/checks/mhka_2026-11-29/RUN_NOTES.md`, `docs/predictor/FORECAST.md`.

## 1. Opening (1 minute)

- Malaria only (user decision, 14 November 2026). Source: the NCVBDC district tables for 2022–2025, one row per district, checked against the printed state totals.
- Three kinds of map: **what was reported** (cases), **how common it was** (rate per 1,000 people), **where the environment suits malaria** (model).
- One sentence to remember: *the best predictor of next year's malaria in a district is last year's malaria; the environment models do not beat it.*

## 2. Case map (2 minutes)

**Layer:** `New states - malaria observations` → `Jharkhand - 24 map units, NCVBDC malaria 2022-2025` → `Jharkhand | Malaria 2023 | Total cases (indigenous + imported)`. (Export: `maps/demonstration/jharkhand-malaria-2023-total-cases.png`.)

Say:
- Jharkhand reported **34087** cases in 2023, all of them listed as indigenous (34087 / 0) ([STATUS.md](STATUS.md), section 1).
- The indigenous layer carries a warning, "no imported cases reported". Jharkhand reports 0 imported cases in every row. We show that as a reporting note, not as a proven zero.
- Grey means no data; white means a reported 0. They are not the same.
- A count map favours big districts. That is why the next map is a rate.

## 3. Rate map (2 minutes)

**Layer:** `Jharkhand | Malaria 2023 | API, total cases per 1,000 population`. (Export: `maps/demonstration/jharkhand-malaria-2023-api.png`.)

Say:
- API = annual parasite incidence: cases per 1,000 people per year. The population is the NCVBDC population of the same year.
- Compare it with the case map: a district with many people can have many cases and still a low rate.
- Some districts have **no rate on purpose**. Where the NCVBDC population does not fit the Census 2011 population of the district in two or more years (rule D5), the rate is marked unvalidated and left out. The count stays on the map. Example: in Chhattisgarh, Bastar, Dakshin Bastar Dantewada, Surguja, Durg and Raipur have counts but no validated rate in this project (`docs/planning/checks/b9_2026-11-30/RUN_NOTES.md`, Part 4). The national map in section 4 shows their rates after a second check (see there).

## 4. Whole of India (2 minutes)

**Project:** `maps/interactive/india-mosquito-atlas.qgz`. **Layer group (top):** `District malaria 2022-2025, all mapped states (choose one)`; start on `India districts | Malaria 2025 | API, total cases per 1,000 population`. (Exports: `maps/demonstration/india-district-malaria-2025-api.png` and `-2025-total-cases.png`.)

How to use it: the group allows one layer at a time. Expand it with the arrow and tick another year or measure; the others switch off. Click a district with *Identify Features* to see its cases, rate, population basis and flags.

Say:
- **682** district map units from **36** states and union territories, one colour scale for the whole country, pooled over 2022–2025, so colours compare across states and years (`docs/planning/checks/demo_national_2026-12-06/national_2025_facts.txt`).
- The highest 2025 rates are in the forest districts of south Chhattisgarh and south Mizoram: Bijapur (Chhattisgarh) API **30.56**, Lawngtlai (Mizoram) **30.01**, Narayanpur (Chhattisgarh) **21.67** (same file, sorted by API).
- The most 2025 cases are elsewhere: Pashchimi Singhbhum (Jharkhand) **16553**, Kalahandi (Odisha) **13034**. Switch to the total-cases layer to show it: counts and rates pick different districts (same file, sorted by total cases).
- In 2025, **680** of 682 map units have a rate. **625** use the NCVBDC population as printed, **42** use the Census 2011 population because the NCVBDC population failed the check, and **13** use the NCVBDC population after a check together with the districts split from them (same file, `api_basis_2025`). The field `api_basis_<year>` says which, for every district.
- **74** map units reported 0 cases in 2025 (white), which is not the same as grey (same file).

## 5. Model map (3 minutes)

**Layer:** `State models — malaria suitability, version 2 V2-H (2022–2025)` → `Odisha | 2025 | V2-H | district mean score` (then the `suitability score, 1 km` layer under it).

Say what the model is:
- V2-H scores each 1 km cell for **habitat**: a monthly climate index times the larger of forest-stream habitat and built-up share (`docs/methods/malaria_method_v2.md`, 5.2). It uses no case data.
- V2-H was chosen before the test, on Madhya Pradesh and Jharkhand 2022–2023 only: mean Spearman rho **0.420** for V2-H against **0.191** for version 1 (`docs/planning/DECISIONS.md`, 29 November 2026).

Then the test results (rho = how well the district ranking matches the reported rate; +1 is perfect; mean over 2024 and 2025):

| State | Version 1 | V2-H | Last year's rate | Reading | Source |
| --- | --- | --- | --- | --- | --- |
| Odisha | −0.678 | +0.378 | +0.954 | V2-H better than version 1; last year's rate better than both | `checks/b9_2026-11-30/RUN_NOTES.md` |
| Chhattisgarh | −0.161 | +0.832 | +0.968 | same | same |
| Maharashtra | +0.603 | +0.620 | +0.849 | no gain over version 1; last year's rate better | `checks/mhka_2026-11-29/RUN_NOTES.md` |
| Karnataka | +0.205 | +0.109 | +0.598 | no gain over version 1; last year's rate better | same |

Say:
- In Odisha and Chhattisgarh, V2-H clearly beats version 1 (difference +1.056, 95% interval +0.66 to +1.34; and +0.993, +0.32 to +1.48). Part of that is version 1 being wrong: it ranks Odisha almost in reverse.
- In Maharashtra and Karnataka, V2-H gives no gain (Maharashtra +0.017, interval −0.10 to +0.14).
- **In all four states, last year's rate beats V2-H**, and once last year's rate is known, V2-H adds no clear information.
- So the model map shows *where the environment suits malaria*, not *where malaria will be*.

## 6. Next year (1 minute, optional)

- `Next year: 2026 forecast (persistence)` → `2026 forecast API (16 states)`. It **is** last year's rate plus an 80% range, not a mosquito model. For 408 map units it expects **184679** indigenous cases in 2026 (range 145985.3 to 255845.2) (`docs/predictor/FORECAST.md`, section 5). In the 2025 backtest, the ranking was good (pooled rho +0.8259) and 0.7917 of districts fell inside the range, but the range is too narrow in high-burden states (Chhattisgarh and Odisha 0.3333) (`FORECAST.md`, section 4).
- `Next year: suitability outlook`: the mean V2-H score of 2022–2025 and its yearly spread. Not a weather forecast and not a case forecast.

## Likely questions, with answers

**"Kerala looks the most suitable on the outlook map, but it has almost no malaria. Why?"**
The outlook shows environment only. Kerala is warm, humid and green, so the habitat score is high. But in 2025 Kerala reported 27 indigenous cases against 1117 imported (`FORECAST.md`, section 6); its cases are mostly caught after travel. Suitability is not risk; control, testing and importation are not in the model.

**"Why is Gadchiroli not a hotspot? It has the highest rate in Maharashtra."**
It is in the high-high group every year, but only 3 of its neighbours are inside Maharashtra; its other borders are with Chhattisgarh and Telangana, which were not in that analysis. With so few neighbours the local test is weak (2022: p 0.031, false-discovery q 0.1206), so it does not pass the correction (`HANDOFF_B.md`, HOT-01 entry). The clear pattern in the hotspot analysis is that *low* rates cluster, in Marathwada.

**"Why is the forecast just last year's rate?"**
Because nothing we tried beat it. On the predictor hold-out, a ridge regression did worse than last year's rate, and a two-year mean did not beat it (`FORECAST.md`, section 1). We report the honest baseline instead of a model that looks clever.

**"Was the test blind?"**
No, and we say so. The 2024 and 2025 values of the test states were opened in an earlier predictor run on 25 November 2026, before the V2 freeze. The V2 method and settings were fixed on Madhya Pradesh and Jharkhand 2022–2023 before the V2 test, and the test was run once (`DECISIONS.md`, 26 November 2026). It is a pre-registered test with known exposure, not a blind test.

**"Why are some districts grey or missing?"**
Grey is no data; white is a reported 0. Districts created after the 2011 boundary file are added into their parent district (for example Malerkotla into Sangrur, Agar-Malwa into Shajapur); a few new Rajasthan districts have no single parent and stay unallocated. On the national map only two kinds of grey are left: nine Kashmir-division districts in 2022–2023, which the source does not list, and Bangalore (Karnataka) in 2022, 2023 and 2025, whose NCVBDC population is 0.17 to 0.57 of the Census 2011 figure (`docs/planning/checks/national_fallback_2026-12-06/bangalore_ratio.txt`). The hatched area in the north of Jammu and Kashmir is not grey: it is the boundary file's polygon named 'DATA NOT AVAILABLE', for which NCVBDC lists no reporting unit in any year (legend: *No NCVBDC reporting units*).

**"Andhra Pradesh has only 13 districts on the map. It has 26."**
The boundary file is from before the April 2022 reorganisation and has the 13 old districts (`docs/planning/checks/andhra_2026-12-05/polygons.txt`). Each new district is added into the old district that held its headquarters. Eight new districts also took land from a second old district; those parts are drawn in the wrong old district, and the crosswalk notes name each one (`data/observations/ap/crosswalk_ap.csv`). A newer boundary file would fix this; that needs a download decision.

**"Some rates use the Census 2011 population. Is that right?"**
Only where the NCVBDC population failed the check. Census 2011 is older than the report year, so those rates are probably a little too high; every such district says so in `flags_<year>`. In Chhattisgarh, Gujarat and Tripura the national map instead checks an old district together with the districts split from it (for example West Tripura with Khowai and Sipahijala: ratio 1.01 to 1.02), and then shows its own NCVBDC rate (`docs/planning/checks/national_fallback_2026-12-06/build_output.txt`).

## Limits to say out loud

1. Reported cases depend on testing and reporting; a low count is not proof of low transmission.
2. The place of diagnosis is not always the place of infection (imported cases).
3. District rates cannot confirm a 1 km pattern or a mosquito species.
4. The temperature and humidity limits come from one national paper; they are not fitted to the local vectors.
5. Only about 20 to 50 districts per state in the tests (Chhattisgarh 21, Odisha 29, Karnataka 29, Maharashtra 34): intervals are wide.

## Open issues found while preparing (for the owner)

- Fixed on 11 December 2026 in the merged project: the hold-out years 2024-2025 show for all five V2 states, the V2-H label names the hold-out results, and `STATUS.md` no longer says "V2 inputs are pending".
- Desktop rehearsal in QGIS: still to do (Lane B with the owner).
