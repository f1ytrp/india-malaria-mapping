# Independent review of PROJECT_REPORT.md (Lane B task B13)

Written 7 December 2026 (2026-12-07T13:08Z, `date -u`) by Lane B. The report under review is `docs/report/PROJECT_REPORT.md` as on main `3067486`. I did not edit the report. Line numbers below refer to that version. The evidence is in `docs/planning/checks/b13_2026-12-07/`.

## Summary

- **Numbers:** 50 of 50 sampled values agree with their source line. 48 of the 50 rows are fully correct. 2 rows cite a line number that is now 6 lines out of date. A run over all 284 rows (an extra) found the same problem in 9 rows, all in `docs/methods/malaria_method_v2.md`. It also found 4 rows that cite files outside the repository. No value is wrong.
- **Claims:** most result claims match their evidence. Five are worded too strongly, and one sentence contradicts section 9 (the test count). See the claim table.
- **Reader:** the hardest parts are the overloaded words ("hold-out", "transfer check", "development years"), unexplained short names, and source citations without a folder.
- **Missing:** no figure (not one map or plot in a mapping report), no definition list, no sample-size table for the tests, and no statement of how the 682 map units relate to districts.

## 1. Number check (50 random rows, seed 13)

- **Code:** `docs/planning/checks/b13_2026-12-07/number_check.py`. Seed 13; Python `random.Random(13).sample` over the 284 rows of the main table of `REPORT_SOURCES.md`. A 5-column summary table in the same file is skipped.
- **For each row:**
  - The script opens the source file at the stated line and checks that the quoted text is in it.
  - It checks that each number in "Number(s) in report" is in that source line and in the report.
  - The comparison treats the minus sign U+2212 as `-`, backticks as `'`, and runs of whitespace as one space, because `REPORT_SOURCES.md` writes the quotes that way. A quote cut with `...` counts as matching if its text is there. A row that cites two lines ("4, 6" or "1-2") is compared with both lines joined by " / ".
- **Output:** `number_check.txt`, one line per row: row, report value(s), source file:line, line matches quote, numbers found in the source line, numbers found in the report, OK or MISMATCH.
- **Result** (last line of `number_check.txt`): `OK 48 of 50; MISMATCH 2`.

| Row | Report value | Source | Problem | Where the quoted line is now |
|---|---|---|---|---|
| 91 | 0.05 | `docs/methods/malaria_method_v2.md:242` | line number out of date | line 248 |
| 96 | 2026-11-16T12:07Z | `docs/methods/malaria_method_v2.md:4` | line number out of date | line 10 |

In both rows the quoted line exists word for word and holds the report's value. Only the line number is wrong. The method file got a 6-line status note on 7 December (commit `da68c0c`, "method fill rule marked fixed") after these rows were written.

**All 284 rows (extra check, `number_check_all_rows.txt`, last line `OK 269 of 284; MISMATCH 15`):**

- **9 rows** (83, 84, 85, 86, 89, 91, 94, 95, 96) cite `malaria_method_v2.md` 6 lines too low, for the same reason.
- **4 rows** (254, 255, 270, 271) cite temporary page-text files outside the repository. Those are text extracts of two papers in the owner's temporary folder, which are not in the repository, so nobody else can check them.
- **Row 153** lists "10; 36": the 10 is the old count named in the quantity column, not a value of the source line. This is not an error.
- **Row 278** quotes "Exports missing for Bihar (6): ... / Pixel box: ..." with `...` in the middle, which my check does not handle. The two lines hold both values. This is not an error.

## 2. Claim check

Every sentence that claims a result (better, worse, beats, no gain, significant, reproduced, helps or does not help). "Supported" means that the cited evidence holds the claim as written.

| # | Line | Claim (short) | Evidence file | Verdict |
|---|---|---|---|---|
| 1 | 9 | V2-H ranked districts better than version 1 in Odisha and Chhattisgarh | `checks/b9_2026-11-30/RUN_NOTES.md` (V2-H minus V1 +1.056 and +0.993, intervals above 0) | Supported. The abstract should add that these are transfer checks and that Chhattisgarh used 21 of 26 units |
| 2 | 9 | "It gave no gain over version 1 in Maharashtra and Karnataka" | `checks/mhka_2026-11-29/RUN_NOTES.md` | **Too strong.** The file says "not shown to be better". Maharashtra is +0.017 (−0.10 to +0.14), a small gain that is not shown. Say "no clear gain" |
| 3 | 9 | Last year's rate ranked districts better than any suitability score in all four states | Table 9; both RUN_NOTES | Supported for V2-H (all four intervals below 0). For version 1 the point values are lower still, but no V1-minus-baseline interval is given. "Any" is a little wide; "better than both scores" is exact |
| 4 | 9 | "A separate predictor test gave the same answer" | `docs/predictor/REPORT.md` sections 3, 4, 6 | **Too strong.** The hold-out compares B0, B1 and M1 only. The environment model (M2) was scored on 8 development state-steps only (report limitation 11). Say "showed that nothing beat last year's rate; the environment term was tested on development data only" |
| 5 | 9 | "The tests were fixed before they were run" | both RUN_NOTES; `docs/predictor/REPORT.md` section 2 | Supported, with two caveats the abstract leaves out: the Odisha and Chhattisgarh protocol 2 was written 16 s before the run (22:50:09Z and 22:50:25Z) after a code change, and the owner has not read the Maharashtra and Karnataka protocol (limitation 4). The outlook backtest has no dated record (section 4.7) |
| 6 | 62 | The failed checks that remain are source problems, not code errors | `checks/rest_2026-12-01/layers_output.txt` lines 15–16; `sums_2022_2024.txt` | Supported. The 2 failed layer checks in Table 1 are Andaman and Nicobar 2023 (397 vs 398) and Tamil Nadu 2025 (192 vs 189), both listed. Table 1 does not say which they are |
| 7 | 68 | Independent "second route" checks agree with the layers | `HANDOFF_B.md` B10; both RUN_NOTES | Supported. "Independent" means a different code path, not a different person, except for B10 |
| 8 | 79 | "The last full run printed `Ran 218 tests`" | `checks/atlas_rank_2026-11-30/unittest.txt` line 49 | **Out of date.** Section 9 (line 500) cites a later full run: `Ran 256 tests`, `OK (skipped=1)` (`checks/area_tool_2026-12-07/full_suite.txt`). The two sentences contradict each other |
| 9 | 98 | The group check of 14 old districts restored 55 district-years in Chhattisgarh, Gujarat and Tripura | `checks/jk_style_2026-12-06/build_output.txt` lines 50–65 | Supported (14 groups listed; "map-unit years filled: 55") |
| 10 | 254 | 680 of 682 units have an API; 2 have none | `checks/demo_national_2026-12-06/national_2025_facts.txt` | Supported. The two units are Bangalore and the Jammu and Kashmir polygon "DATA NOT AVAILABLE" (my check of the national layer). The report does not name them, and so it does not say that one of the 682 "map units" is a polygon with no reporting unit |
| 11 | 269 | "The gain comes from Jharkhand; Madhya Pradesh is level" | Table 7, `HANDOFF.md` | Supported |
| 12 | 301 | V2-H is "clearly better" than version 1 in Odisha and Chhattisgarh | `checks/b9_2026-11-30/RUN_NOTES.md` | Supported by the success rule (interval above 0). The same sentence rightly gives the reason (version 1 reversed in Odisha) |
| 13 | 302 | V2-H is not shown better than version 1 in Maharashtra or Karnataka | `checks/mhka_2026-11-29/RUN_NOTES.md` | Supported, the same words as the evidence |
| 14 | 303 | Last year's rate beats V2-H in all four states; V2-H adds no clear information after it | both RUN_NOTES, Part 3 | Supported |
| 15 | 309 | "The environment score did not help (M2 +0.577 against M1 +0.581)" | `docs/predictor/REPORT.md` section 3 | Supported as a point value only: no interval is given for M2 minus M1, and it is development data. Add "on 8 development state-steps, no interval" |
| 16 | 322 | Last year's rate ranks districts well almost everywhere | `docs/predictor/REPORT.md` section 4 | Supported (+0.534 to +0.983) |
| 17 | 353 | "The ranking is good, but the range is badly calibrated" | `docs/predictor/FORECAST.md` section 4 | Supported per state. The pooled coverage is 0.7917, close to 0.80, so say "badly calibrated within states" to avoid a reader reading it as the pooled range |
| 18 | 368 | "The pattern of suitability barely changes from year to year" | `docs/predictor/OUTLOOK.md` | Supported (rho 0.936 to 0.991) |
| 19 | 392–396 | Suitability did not beat last year's rate; "tested this in three ways, and all three point the same way" | Tables 8–10 | **Too strong** as "three ways". Items 1 and 3 overlap: both use development states, and item 3's environment term (M2) is development-only. Only item 2 is on states not used for selection. Say "one test on held-out states and two on development data" |
| 20 | 395 | V2-H beat version 1 "only where version 1 was wrong" | Table 9 | **Loose.** "Wrong" is not defined. In Chhattisgarh version 1 is −0.161, weakly negative. Say "only where version 1 had a negative rank correlation" |
| 21 | 398 | Consistent with an expectation written before any model ran | `docs/methods/jharkhand_malaria_method.md` line 12 | Supported (the line states the expectation) |
| 22 | 407 | V2-H gains over version 1 in two states but not in the other two | Table 9 | Supported |
| 23 | 412 | "Low-rate districts form significant clusters in Maharashtra" | `HANDOFF_B.md` HOT-01 entry, line 369 | Supported (low-low clusters in Marathwada) |
| 24 | 412 | The outlook "can serve as an environment map where no case data exist" | `docs/methods/jharkhand_malaria_method.md` section 1 | **Too strong.** The cited line is an aim written before the work, not a result. Section 9 itself says the score is untested outside six states. Say "is offered as an environment map where no case data exist; it is not validated there" |
| 25 | 450 | Scoring the 2026 forecast "is the next clean test" | `docs/predictor/FORECAST.md` | Supported: 2026 values do not exist yet. Because DECISIONS.md bans "clean" for the eight exposed states, add "(the 2026 table is not yet published, so nobody has seen it)" |
| 26 | 498 | A Kerala pack reproduced the checked runs | `checks/area_tool_2026-12-07/check_kerala_equality.txt` | Supported. B12 also reproduced the tool on a second computer: district values within 1.2e-13, 23 of 30 rasters identical (`checks/b12_2026-12-07/RESULT.md`). The report could cite it |
| 27 | 500 | "The full project suite passed: Ran 256 tests, OK (skipped=1)" | `checks/area_tool_2026-12-07/full_suite.txt` | Supported, but see claim 8 |

## 3. Reader check: the 10 hardest places

| # | Line | What is hard | Clearer sentence (suggestion) |
|---|---|---|---|
| 1 | 9 | The abstract uses "held-out", "development data" and "froze" without saying what they are, then says the tests "were not blind" | "We chose V2-H on two states (Madhya Pradesh and Jharkhand, 2022–2023), recorded the choice with file hashes, and then compared it on four other states for 2024–2025. Those later values had already been opened in an earlier run, so the comparison is fixed in advance but not blind." |
| 2 | 167–176 | Four roles (development, primary hold-out, description only, transfer check) with no plain meaning | Add a column "What it means": "used to choose the method"; "main test"; "shown, not tested, because almost all cases are imported"; "extra test in two states added after the plan" |
| 3 | 178 | Outcome and baseline for Maharashtra change by year in one sentence | "For Maharashtra we use total cases instead of indigenous cases in 2024 (outcome) and 2025 (baseline), because the 2024 split into indigenous and imported is not reliable (section 3.4)." |
| 4 | 180 | "partial rank correlation after last year's API" and "paired block bootstrap" with no explanation | "The partial correlation asks whether the score still ranks districts once last year's rate is known. The interval comes from resampling 1° × 1° squares of districts 2,000 times, so that neighbouring districts are resampled together." |
| 5 | 96–98 | Rule D5, the 0.9–1.6 ratio, "unvalidated", "Census 2011 fallback" and the group check in two paragraphs | Split into numbered steps: 1. use the NCVBDC population; 2. compare it with Census 2011; 3. outside 0.9–1.6 in two or more years means no rate; 4. exceptions (missing Census value, fallback, group check), each with its count |
| 6 | 188–198 | Table 5 names B0–M3 and "ridge", "state effect", "state-steps" without a definition | "A state-step is one state and one pair of years (for example Bihar 2023→2024). Ridge is a linear regression with a penalty that keeps the weights small." |
| 7 | 204 | The 80% range formula and "clamped so that the range always holds the point forecast" | "The range is last year's rate moved up and down by the 10th and 90th percentile of past one-year changes (on a log scale). If both percentiles have the same sign, the range is widened to include last year's rate." |
| 8 | 326 | "184679.0 indigenous cases" and "145985.3 to 255845.2": decimals of cases, no thousands separators | "about 185,000 indigenous cases (80% range about 146,000 to 256,000)" |
| 9 | 430–433 | Limitations 1–4 mix method history, the exposure, team-plan breaches and protocol review | Put one plain sentence first: "Three things weaken the tests: the method was written after version 1 results were seen; the test values were opened early; and some steps loaded test values into memory without printing them." Then the details |
| 10 | 498–501 | Sources such as `[check_betul_district.txt]`, `[test_area_tool.txt]`, `[full_suite.txt]` and `[timings.txt]` have no folder | Write the full path `docs/planning/checks/area_tool_2026-12-07/...`, as everywhere else in the report |

Smaller points:
- "OLD", "C+" and "C−" are used before they are defined (line 139 and line 271).
- "Mc#" is never explained.
- "API" is defined in 4.1, but used in 2.2 first.
- Line 43's hash sits beside a CSV name in its source line. It is the hash of the PDF (`scripts/observations/parse_ncvbdc_malaria_2025.py` lines 21 and 216; I confirmed it with `sha256sum`), so citing the script constant would be clearer.

## 4. What a reviewer would ask for that the report does not have

1. **Figures.** The report has no figure. A mapping report needs at least:
   - the national 2025 API map;
   - one V2-H suitability map next to the API map for the same state;
   - a scatter plot of district score against API;
   - a bar chart of the Table 9 differences with their intervals;
   - the backtest coverage by state.

   `docs/report/BEFORE_AFTER.md` Figure 1 (coverage) could be added. P17 FIGURES-LIT is the slice for this.
2. **A definitions box:** API, indigenous and imported, map unit, reporting unit, state-step, hold-out, transfer check, freeze, Spearman rho, partial rho, block bootstrap, 80% range.
3. **Sample sizes in Table 9:** the number of districts and blocks per state and year. They are in the text (5.3 bullets) but not in the table.
4. **Map units against districts:**
   - 682 map units is not 682 districts: some are unions (Mumbai, Raigarh group), some are old parents holding new districts, and one is the J&K "DATA NOT AVAILABLE" polygon.
   - The report should give the number of NCVBDC reporting units per year beside the 682.
5. **Multiple comparisons:** many state-years and candidates are compared, and the report does not say whether any correction was considered (only HOT-01 uses Benjamini–Hochberg).
6. **Comparison with published work:** the discussion cites papers for reasons, but no table compares this project's rho or design with published district studies. That is P17.
7. **Reproduction on a second computer:** the report says checks were scripted, but it does not cite B12 (`docs/planning/checks/b12_2026-12-07/RESULT.md`).
8. **Data and code availability statement:** whether the repository is public, the licence of the NCVBDC tables and the internal Maharashtra note, and where the Earth Engine exports can be obtained.
9. **Authors, affiliations and the date of each source download** (line 4 says TODO).
10. **Uncertainty for the observation maps:** the report treats the reported counts as exact. One sentence on reporting completeness, and on what a reported 0 means, would answer an obvious question.

## Rows for the owner

All are changes to `docs/report/PROJECT_REPORT.md` or `docs/report/REPORT_SOURCES.md`, which Lane B does not edit in this slice.

| Where | Change |
|---|---|
| Report line 9 (abstract) | "no gain" → "no clear gain"; "gave the same answer" → "showed that nothing beat last year's rate; the environment term was tested on development data only" |
| Report line 79 | Replace "The last full run printed `Ran 218 tests`" with the 256-test run of 7 December (`docs/planning/checks/area_tool_2026-12-07/full_suite.txt`), or say "on 30 November" |
| Report lines 392–396 | "tested this in three ways" → "one test on held-out states and two on development data" |
| Report line 395 | "where version 1 was wrong" → "where version 1 had a negative rank correlation" |
| Report line 412 | "can serve as an environment map where no case data exist" → "is offered as ...; it is not validated there" |
| Report line 353 | "badly calibrated" → "badly calibrated within states (pooled coverage 0.7917)" |
| Report line 254 | Name the two units with no 2025 API: Bangalore and the J&K "DATA NOT AVAILABLE" polygon |
| Report lines 498–501 | Give the full folder path for the four area-tool sources |
| Report section 9 or 4.9 | Cite B12 (`docs/planning/checks/b12_2026-12-07/RESULT.md`) for reproduction on a second computer |
| Report, new | A figure section (P17) and a definitions box |
| `REPORT_SOURCES.md` rows 83, 84, 85, 86, 89, 91, 94, 95, 96 | Add 6 to the line number (`docs/methods/malaria_method_v2.md`, after the 7 December status note) |
| `REPORT_SOURCES.md` rows 254, 255, 270, 271 | Save the two paper text extracts in the repository (for example `papers/v2/` or a check folder) and cite them there, or cite the PDF page |
| `SLICES.csv` | REPORT-CHECK → done when merged |
