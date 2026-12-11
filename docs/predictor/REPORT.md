# Predictor report: can anything beat last year's malaria rate?

Written 2026-11-26. Branch `pred-p7-report`. Status: **proposal track, nothing merged into `main`.**
Every number below is copied from an output file named in brackets. Plan: `docs/planning/predictor/PREDICTOR_PLAN.md`.

## 1. Answer

**No.** We built a predictor test for next year's district malaria rate (indigenous API per 1,000 people). Last year's rate (candidate B0) was the best candidate in development, so it was frozen as the selected one. On the hold-out it was not beaten: the ridge model that adds last year's tests examined (M1) was worse, and the two-year mean (B1) was not shown to be different [`states/predictor/holdout/summary.json`]. The predictor therefore **makes no claim over last year's rate** [`summary.json`, field `claim`].

This was the outcome the plan expected before any model was fitted [`PREDICTOR_PLAN.md`, section 4.3].

## 2. What was tested

- **Target:** `log(API of the next year + 0.1)`. **Forecast** made from earlier years only.
- **Candidates** [`P4_PROTOCOL.md`, section 2]: B0 last year's API; B1 mean of the last two years; M1 ridge on last year's API, tests examined and a state effect; M2 = M1 plus the version 1 OLD environment score; M3 = M2 plus last year's change.
- **Development data:** Madhya Pradesh, Jharkhand, Uttar Pradesh, Bihar, Rajasthan, Punjab, Haryana, Uttarakhand, Himachal Pradesh. The development panel has 1,086 rows over 34 state-years; Rajasthan 2024 and 2025 are left out [`data/predictor/panel_dev.csv`, `docs/planning/predictor/checks/p1_2026-11-26/panel_summary.txt`].
- **Hold-out:** Maharashtra, Karnataka, Odisha, Chhattisgarh (primary, 8 state-steps), Kerala, Gujarat, Mizoram, Tripura (description). The hold-out panel has 736 rows over 32 state-years [`docs/planning/predictor/checks/p6_2026-11-26/` and the run of `build_panel_holdout.py`].
- **Order of events** (`date -u`): protocol 2026-11-25T22:16:02Z; penalties 22:16:48Z; selection 22:17:13Z; freeze 22:25:28Z; hold-out run 22:38:09Z [`P4_PROTOCOL.md`, `penalty.json`, `selection.json`, `freeze.json`, `run_record.json`].

## 3. Development result

Mean Spearman rho over the 8 common state-steps, leave-one-year-step-out [`docs/planning/predictor/checks/p4_2026-11-26/p4_summary.txt`]:

| B0 | B1 | M1 | M2 | M3 |
|---|---|---|---|---|
| +0.608 | +0.637 | +0.581 | +0.577 | +0.542 |

- B1 scored highest, but the two best were within 0.05, so the simpler B0 was selected by the rule [`selection.json`].
- Over all 22 state-steps, M1 minus B0 was −0.0110 in rho; M1 had the higher rho in 7 of 22 steps [`p4_summary.txt`].
- The environment score did not help: M2 +0.577 against M1 +0.581 [`p4_summary.txt`].
- Weakest development case: Bihar 2024, where B0 had rho −0.213 [`p4_summary.txt`].

## 4. Hold-out result (opened once)

Mean rho over the 8 primary state-steps [`states/predictor/holdout/summary_table.txt`]: B0 **+0.845**, B1 +0.830, M1 +0.779.

Difference from B0, with the paired block-bootstrap interval (2,000 resamples, 1,996 used) [`summary.json`]:

| Candidate | Mean difference in rho | 95% interval |
|---|---|---|
| B1 minus B0 | −0.016 | −0.046 to +0.017 |
| M1 minus B0 | −0.067 | −0.111 to −0.024 |

Primary state-steps, rho with the actual API [`summary_table.txt`]:

| State, year, outcome | Units | B0 | B1 | M1 |
|---|---|---|---|---|
| Chhattisgarh 2024 indigenous | 21 | +0.953 | +0.949 | +0.960 |
| Chhattisgarh 2025 indigenous | 21 | +0.983 | +0.991 | +0.983 |
| Karnataka 2024 indigenous | 29 | +0.663 | +0.572 | +0.464 |
| Karnataka 2025 indigenous | 29 | +0.534 | +0.484 | +0.187 |
| Maharashtra 2024 total | 35 | +0.907 | +0.909 | +0.915 |
| Maharashtra 2025 indigenous | 35 | +0.812 | +0.841 | +0.815 |
| Odisha 2024 indigenous | 30 | +0.962 | +0.943 | +0.957 |
| Odisha 2025 indigenous | 30 | +0.949 | +0.947 | +0.950 |

Reading: last year's rate ranks the districts well almost everywhere (rho from +0.534 to +0.983 here). The extra features add nothing, and in Karnataka they hurt. Karnataka is the weakest of the four primary states for every candidate.

Description only (not part of the success rule) [`summary_table.txt`]: Maharashtra 2024 indigenous B0 +0.296 (the 2024 indigenous split is not reliable, `DECISIONS.md` D4); Kerala indigenous B0 +0.529 (2024) and +0.366 (2025), M1 +0.789 and +0.349 (14 districts, almost no indigenous cases); Tripura was not scored (5 units, below the minimum of 8).

## 5. What this says about the suitability maps

- A map that scores the environment only (version 1) had no useful link with reported malaria in Jharkhand and Madhya Pradesh, and last year's rate beat it [`docs/planning/HANDOFF.md`, JH-MODEL and MP-MODEL updates; Jharkhand baseline rho +0.944 and +0.950, Madhya Pradesh +0.824 and +0.702, reproduced by the panel in `checks/p3_2026-11-26/p3_check.txt`].
- The predictor test points the same way: even adding last year's rate to the environment does not beat last year's rate.
- Compared with the earlier presentation deck (`Malaria_MCE_Presentation.pptx`, outside this repository): the deck reports rho +0.289 (Uttar Pradesh) and +0.597 (Uttarakhand) for the environment model alone, on 2023 data and a different outcome. Last year's rate alone reaches +0.534 to +0.983 on the hold-out state-steps above. These are not like-for-like numbers; they show the size of the persistence benchmark that any model has to clear.

## 6. What these data cannot show

- **Annual data only:** no monthly or seasonal forecast, no early warning.
- **Few steps:** three year-to-year steps per district at most; intervals are wide.
- **Environment tested on little:** M2 and M3 could be scored on 8 development state-steps only, because the committed environment tables cover 2023 for most older states, and none exist for the hold-out states. So the negative result for the environment is weaker than for M1.
- **No control or testing information:** spraying, nets, treatment and testing quality are not in the model. Tests examined is a partial stand-in only.
- **Imported cases:** the place of diagnosis is not always the place of infection.
- **Reporting changes:** units split or merge between years (for example Chhattisgarh 28 to 33 units). Rules are in the crosswalks.

## 7. Disclosures

1. **Hold-out spent for V2.** The 2024 and 2025 malaria values of Maharashtra, Karnataka, Kerala, Odisha and Chhattisgarh (and Gujarat, Mizoram, Tripura) are now open. The owner's V2 plan reserves the same values for its own test (`malaria_method_v2.md`, section 9.3). The user chose a separate freeze record for the predictor (`DECISION_REQUEST.md`, answers); the owner has not been recorded as agreeing.
2. **Rules that differ from the shared layer builder** [`scripts/predictor/build_panel_holdout.py`, docstring]: a unit with no Census 2011 value is not flagged (the shared builder treats it as unvalidated; question D5 is still open); no imputed denominators; Maharashtra 2025 Mc# population is not added to the district denominator (decision of 13 Nov 2026).
3. **Karnataka 2025:** the indigenous split has the documented source mismatch (district rows against the printed state row); total cases pass.
4. **Units not scored:** Karnataka scores 29 of 36 units and Chhattisgarh 21 of 33, because the others have no usable rate; Karnataka A.M.U.-type units stay unallocated (12 unit-years in the exclusions file) [`data/predictor/panel_holdout_exclusions.csv`].
5. **Environment inputs** for the development states come from committed district tables, not rasters; the raster recalculation planned in section 4 of the plan was replaced by an identity check (OLD score equals the weighted layer means for 296 district-years, largest gap 0.0005) [`checks/p2_2026-11-26/p2_check.txt`].
6. The protocol was written before any model was fitted and the penalties were written before the results; the freeze still verified after the hold-out run [`checks/p6_2026-11-26/p6_run.txt`].

## 8. Next decisions

1. Owner: accept the separate predictor freeze, or treat the V2 hold-out for these states as spent.
2. Owner: D5 (does "no Census 2011 value" count as a flag?), which decides how many Chhattisgarh, Gujarat and Tripura units have a rate.
3. Optional: get the full Earth Engine exports and test M2 and M3 on more steps. That would be a new protocol version; the present hold-out is spent for the changed parts.
4. Decide what, if anything, merges into `main`. Suggested: the report and the panel files only.
