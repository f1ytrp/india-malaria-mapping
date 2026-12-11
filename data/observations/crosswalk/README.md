# Reporting-unit crosswalk (GEO-01)

Built 12 November 2026 by slice GEO-01.

| File | Content |
| --- | --- |
| `crosswalk.csv` | 748 rows. 488 rows cover every NCVBDC malaria reporting unit (five states, 2022–2024): 476 mapped, 12 unallocated. 260 rows cover the Maharashtra note's dengue and chikungunya tables, 2021–2024: 27 corporations (31 printed names, because 4 are spelled differently in the chikungunya table) and 34 districts, × 4 years. |
| `population_check.csv` | NCVBDC population per map unit and year, divided by the Census 2011 population of the same polygon(s). It tests whether the mapped footprint is plausible. |

Rebuild and check: `python -I scripts/observations/crosswalk.py` (exit code 1 if a check fails). The script holds the rules; the CSV is its output. Do not edit the CSV by hand.

In `population_check.csv`, `census_unavailable` marks a missing or incomplete Census 2011 comparison. Rates still use the same-year NCVBDC denominator. `review` marks a missing or nonpositive NCVBDC denominator or a ratio outside the D5 range where the Census comparison is complete.

## Fields

| Field | Meaning |
| --- | --- |
| `source_id`, `source_state`, `unit_type`, `source_unit_name`, `year` | Key. Equal to the observation-table fields of the same name (`state`, year of `period_start`). `unit_type` is needed because the Maharashtra note has a district "Thane" and a corporation "Thane". |
| `boundary_objectid` | Join key in `output.shp`. Two polygons are joined with `;` (union). Blank = unallocated. |
| `boundary_distcode`, `boundary_distname` | For reading only. Do not join on `distcode`: 33 polygons have `#N/A`, among them **Palghar**. |
| `rule` | `exact`, `rename`, `aggregate_up`, `union_polygons`, `unallocated` |
| `evidence` | Source and reason. Facts marked "(general knowledge, not from a local file)" are dates of district changes that were not checked against a gazette. |

## How to use it

1. Join observation rows to the crosswalk on the key.
2. Group by `boundary_objectid`. Add cases **and** population in the same group (D5; user decision 12 Nov 2026).
3. Never add `state_total` rows. Never map `unallocated` rows; list them in the layer notes.
4. A `;` target is one map unit: dissolve those polygons into one shape (Mumbai + Mumbai Suburban).

## Boundary file: vintage evidence

`data/boundaries/india-districts/output.shp`: 693 polygons, WGS 84, sha256 of `.shp` starts `7e99995611861dcf`, `.dbf` starts `bf33bd60790c7fb2`. No provenance file exists. The attributes `distcode` and `totalpopul` are Census 2011 values. The polygon set is **mixed**:

| Evidence | Implies |
| --- | --- |
| Madhya Pradesh 50 (no Agar Malwa, 2013; no Niwari, 2018) | MP layer from before 2013 |
| Maharashtra 36 with Palghar (2014) | after 2014 |
| Telangana 31 (31 from 2016; 33 from 2019) | 2016–2019 |
| Ladakh present as its own unit (2019) | after October 2019 |
| Dadra & Nagar Haveli and Daman & Diu separate (merged January 2020) | before 2020 |
| Karnataka 30 (no Vijayanagara, 2021) | before 2021 |
| 33 polygons with `distcode = #N/A` and no Census fields (new districts added later, for example Palghar, Gujarat 2013 districts) | layers added after the Census base |

District-change dates are general knowledge. **Thane** has post-2014 geometry (no overlap with Palghar; 4,153 km²) but its Census attribute is the pre-2014 value (11,060,148, which includes Palghar). Do not use the Census fields of this file as population. `population_check.csv` compares Thane and Palghar as one group for this reason.

## Rules by state (malaria)

| State | Rows per year | Rules |
| --- | --- | --- |
| Jharkhand | 24 → 24 polygons | 1:1. Renames: East Singhbum → Purbi Singhbhum; West Singhbhum → Pashchimi Singhbhum; Koderma → Kodarma; Sahebganj → Sahibganj; Saraikela Kharsawan (2022–23) and Saraikela (2024) → Saraikela-Kharsawan. |
| Kerala | 14 → 14 | 1:1. Thiruvananthapu (2024) is a truncated label. |
| Madhya Pradesh | 52 (2022–23), 53 (2024) → 50 | Aggregate up: Agar Malwa / Agar-Malwa → Shajapur (all three years); Niwari → Tikamgarh (all three years); Mauganj → Rewa (2024 only). Renames: Narmadapuram → Hoshangabad; East Nimar and Khandwa (East → Khandwa (East Nimar); Khargone and Khargone (West → Khargone (West Nimar); Narsinghpur → Narsimhapur. |
| Maharashtra | 37 (2022–23), 35 (2024) → 35 map units | Mumbai (2022–23) and Mumbai## (2024) → union of Mumbai + Mumbai Suburban. Pune MC# → Pune (2022–23). **Nashik MC# → Nagpur** (2022–23; the label is probably wrong, see below). Renames: Ahmednagar / Ahilyanagar → Ahmadnagar; Chhatrapati (truncated, 2024) → Aurangabad; Dharashiv (2024) → Osmanabad; Beed → Bid; Buldhana → Buldana; Gondia → Gondiya; Raigad → Raigarh. |
| Karnataka | 36 → 30 + unallocated | Aggregate up: Vijayanagar(a) → Bellary; BBMP# → Bangalore. Bengaluru Urban → Bangalore. 14 more renamed source names across the three years (2014 official names, spellings, "Dakshina" truncated). **Unallocated** (no footnote names a host): A.M.U. Almatti#, A.M.U. Kembhavi#, A.M.U. B. Gudi#, Bhemarayanagudi, A.M.U. (2024, unnamed), U.K.P.N. PURA#. Cases: 2 (2022), 11 (2023), 6 (2024). |
| Odisha | 30 → 30 | 1:1 after spelling. Renames (4 in 2022-24; 8 in 2025, when the PDF uses the common spellings): Angul → Anugul; Balasore → Baleshwar; Boudh → Baudh; Deogarh → Debagarh; Jajpur → Jajapur; Keonjhar → Kendujhar; Nabarangpur → Nabarangapur; Sonepur → Subarnapur. The boundary state name is **Orissa**. |
| Chhattisgarh | 28 (2022), 33 (2023-25) → 27 polygons, 26 map units | The boundary state name is **Chhatisgarh**; its 27 polygons are the districts before the 2020-22 splits. Spelling renames: Dantewada, Kanker (long boundary names), Kabirdham, Korea, Bemetara, Gariyaband, RajnandGaon; truncated 2024 labels (ending in a dash) map to the full name. Six districts have no polygon and are added into their parent (general knowledge, not from a local file; user decision 22 Nov 2026): Gaurela-Pendra-Marwahi → Bilaspur; Sakti → Janjgir-Champa; Manendragarh-Chirmiri-Bharatpur → Koriya; Mohla-Manpur-Ambagarh Chouki and Khairagarh-Chhuikhadan-Gandai → Rajnandgaon. Each parent's population before the split equals parent + new district(s) after it (NCVBDC population column, 2022 against 2023). **Sarangarh-Bilaigarh** took population from two parents (Raigarh fell 456k, Baloda Bazar fell 294k, new unit 751k), so Raigarh, Baloda Bazar and Sarangarh-Bilaigarh are one union map unit (`Raigarh;Baloda Bazar`) in all four years (user decision 22 Nov 2026). `population_check.csv` flags that unit (ratio 2.39) only because Baloda Bazar has no Census 2011 attribute (`#N/A`). |

Notes on the expected rules from the slice plan:

- **Footnotes `#` / `##`:** checked again with `pdftotext -layout` in all three NCVBDC PDFs. No legend. `Mumbai##` population is 13,280k in 2024, the same as `Mumbai` in 2023, so it is the same unit. Meaning of `##` is still unknown.
- **Mumbai = union, all years:** NCVBDC "Mumbai" population (13,125k in 2022) fits Greater Mumbai (Census 2011: 12,442,373 = Mumbai 3,085,411 + Mumbai Suburban 9,356,962), not Mumbai city alone. The source has no Mumbai Suburban row.
- **Mauganj → Rewa:** Rewa 2023 population 2,929k = Rewa 2024 2,165k + Mauganj 2024 764k.
- **Agar Malwa and Niwari** are separate rows in all three years, not only in 2024.
- **"Nashik MC#" is the Nagpur corporation** (user decision 12 Nov 2026). The Maharashtra note (printed pp. 235–236) has district and corporation malaria tables, 2021–2024. Its state totals equal NCVBDC in 2022–2024. Map unit by map unit, the two sources agree everywhere except Nashik and Nagpur in 2022–23, and those two differences cancel: "Nashik MC#" has 3 (2022) and 1 (2023) cases = the note's Nagpur corporation (no other corporation matches; this is the main evidence); the NCVBDC "Nashik" row already equals Nashik district + Nashik corporation (2022: 3 + 4 = 7; 2023: 5 + 0 = 5). Population supports it (a cross-year comparison only): Nagpur 2,434k + "Nashik MC#" 2,763k = 5,197k (2022); Nagpur 2024 (one row) = 5,198k. With the Nagpur rule, every Maharashtra map unit matches the note in all three years.
- **Raigad** includes the Panvel corporation from 2023: NCVBDC 740 = note Raigad 390 + Panvel 350 (2023); 1,547 = 560 + 987 (2024). Panvel had 0 cases in 2022, so the 2022 cases are complete, but the 2022 population (2,699k) probably excludes Panvel.
- **BBMP + Bengaluru Urban:** the 2024 populations are consistent with no overlap (8,635k + 1,599k = 10,234k; Census 2011 Bangalore 9,621,551). This does not prove that the areas do not overlap. In 2022–23 the Karnataka populations are not usable (D5 flags), so overlap cannot be tested in those years.

## Maharashtra note: corporations and districts (for MH-DC)

Source: `data/disease-reports/maharasthra.pdf`, "Corporation wise Dengue Cases" (printed p. 245) and "Corporation wise Chikungunya Cases" (p. 248), 2021–2024. `source_id` = `mh_phd_comprehensive_note_2025`, `unit_type` = `special_unit`. Host evidence: the Census 2011 "District & Corporation wise population" table in the same PDF (printed pp. 3–4), plus a point test (approximate city centre in the host polygon; coordinates are general knowledge).

| Corporation (dengue name; chikungunya name if different) | Host polygon |
| --- | --- |
| Gr. Mumbai | Mumbai + Mumbai Suburban (union) |
| Navi Mumbai; Thane; Kalyan; Ulhasnagar; Meera - Bhaindar (Meera Bhainder); Bhiwandi | Thane |
| Vasai Virar (Vasai - Vairr) | **Palghar** (the Census table lists it under Thane, before Palghar was split from Thane in 2014) |
| Panwel (Panvel Corp.) | Raigarh (created 2016; not in the Census table) |
| Nashik; Malegaon | Nashik |
| PCMC; PMC | Pune |
| Ahmednagar | Ahmadnagar |
| Sangli, Miraj (Sangli,Miraj) | Sangli |
| Nanded-Waghala | Nanded |
| Dhule, Jalgaon, Solapur, Kolhapur, Aurangabad, Parbhani, Latur, Akola, Amravati, Nagpur, Chandrapur | same-name district |

Name rule for MH-DC: names are the printed text. A name printed on two lines is joined with one space ("Navi Mumbai", "Meera - Bhaindar"), except after a hyphen that ends a word ("Nanded-Waghala"). If MH-DC writes other text, change `MH_CORPS` in the script and rebuild.

District rows ("District wise Dengue Cases", printed p. 244; "District wise Chikungunya Cases", p. 247): `unit_type` = `district`, the same 34 names in both tables. 28 are exact names. Renames: Raigad → Raigarh; Ahmednagar → Ahmadnagar; Beed → Bid; Buldhana → Buldana; Gondia → Gondiya; Yeotmal → Yavatmal. Mumbai and Mumbai Suburban have no district row; they get data only from Gr. Mumbai.

**Double-count risk:** most corporations go to a polygon that also receives a same-name district row (for example Nagpur corporation and Nagpur district). This is correct only if the district row excludes the corporation. The PDF supports this for cases (District Total + Corporation Total = State Total in each year). The note has no population in these tables; if MH-DC adds a population, check this again.

## Checks (12 November 2026)

```
crosswalk.csv: 748 rows (488 malaria, 260 Maharashtra note)
  PASS  crosswalk key unique
  PASS  malaria: two-way join, no-data reasons, totals kept after aggregation
  PASS  MH note (dengue, chikungunya): two-way join, 34 districts + 27 corporations
  PASS  MH corporations: city centre lies in the host polygon
```

- Two-way join uses `check_join()` in `scripts/observations/observations.py`, per state and year. Every source row has an entry. Every polygon (Mumbai + Mumbai Suburban as one map unit) receives data in every state-year, so no "no data" reason is needed.
- After aggregation, allocated plus unallocated total cases, indigenous cases and population equal the printed state total in all 15 state-years.
- Maharashtra note: two-way join per table and year. Every printed name has an entry, and every polygon (Mumbai + Mumbai Suburban as one map unit) receives a district or corporation row. An ad-hoc test on 12 Nov 2026 (not saved in `tests/`) removed one row (Yeotmal 2022; Gr. Mumbai); the check then failed in both directions.

## Population review items (`population_check.csv`, ratio outside 0.9–1.6)

Median ratio is 1.19 (growth from 2011). These items do not change the crosswalk. They affect rates (D5).

| Item | Evidence | Effect |
| --- | --- | --- |
| Nashik and Nagpur 2022–23 | Resolved: "Nashik MC#" maps to Nagpur (see rules). Ratios are now 1.06–1.20 in all years. | None. |
| Raigad 2022 | 2,699k (ratio 1.02); 2023: 3,621k. The 2023 cases include Panvel corporation (see rules). | The 2022 population probably excludes Panvel; Panvel had 0 cases in 2022. Label the 2022 Raigad rate "population may exclude Panvel corporation". |
| **Sindhudurg 2024** | 634k; 2022: 841k; 2023: 850k. The NCVBDC 2024 PDF prints the same 634. | User decision 12 Nov 2026 (D5 rule): use the mean of 2022 and 2023, 845.5k, flagged "imputed denominator". MAL-MAP applies it. |
| Karnataka 2022–23 | Bangalore 0.57 / 0.29; Bagalkot 2023 0.05; Bangalore Rural 2023 5.27; Belgaum 2023 1.64. | Already flagged in D5. Apply the D5 PDF check. |
| Smaller steps (inside range) | Kolhapur 5,086k → 4,423k and Sangli 3,641k → 3,158k (2022 → 2023); Jalna 2,327k → 2,850k. | Note only. |

## MAL-2025 additions (14 November 2026)

The crosswalk appends 2025 rows after the complete historical output. The earlier rows and population checks remain byte-identical. Exact PDF lines and the source hash are in `../malaria_ncvbdc_2025_notes.md`.

| New source label | Rule | Evidence |
| --- | --- | --- |
| Bengaluru South | rename → Ramanagara | Ramanagara was renamed Bengaluru South (general knowledge, not from a local file). The 2025 PDF has no Ramanagara row. The boundary uses the older name. |
| Chhatrapati Sambhajinagar | rename → Aurangabad | Full renamed label in the PDF. The district rename is general knowledge, not from a local file. This extends the older truncated-name rule. |
| Nagpur Mc# | aggregate_up → Nagpur | Explicit corporation label in the PDF. The user approved host allocation on 13 November 2026. |
| Pune Mc# | aggregate_up → Pune | Changed capitalization of the older MC# label. The user approved host allocation on 13 November 2026. |
| Thane Mc# | aggregate_up → Thane | Separate corporation row in the PDF. The user approved host allocation on 13 November 2026. |
| Khandwa (East Nimar); Khargone (West Nimar) | exact | Full labels now equal the boundary names. No extra rule is needed. |

The other existing rules are reused. Join checks cover every 2025 reporting unit and every polygon. Each polygon belongs to one map unit. Several source units can enter that same map unit under the approved aggregate-up rules. No 2025 unit is unallocated. Earlier project units remain unallocated and appear only in their layer notes.

**2025 Maharashtra exception:** add the Mc# cases to Pune, Nagpur and Thane. Use each district population once. Do not add the Mc# populations to rate denominators or the Census ratio check. Preserve all printed populations for the raw state-total check. The exact flag is "denominator: district row only; Mc# population overlaps (2023 district + MC sums match 2025 district rows)". This is a user-approved overlap hypothesis for 2025 only. DECISIONS.md records its limits and evidence.

The `ncvbdc_population_000` field is the source denominator used for the footprint test, before D5 imputation. For the three 2025 host districts it uses the district-only exception. The layer property `population_000_source_2025` retains the full raw sum. Persons-to-thousands conversion occurs only in the layer builder's `population_000()` helper, which this script reuses.

Karnataka 2025 Bengaluru Urban fails the population footprint test. D5 leaves its rate unvalidated because several years are flagged. Cases stay mapped. The raw row and mapped feature carry flags. No new entry was added to `PDF_VERIFIED`.

The user approved the exact Karnataka indigenous/imported discrepancy on 14 November 2026. The command now reports `SOURCE_MISMATCH` for this joint tuple and exits 0. Other differences remain `FAIL` and exit 1. Total cases remain `PASS`. No source number was adjusted. The exact values and PDF lines are in the source notes and DECISIONS.md.
