"""GEO-01: crosswalk from reporting units to district polygons, with checks.

Boundary file: data/boundaries/india-districts/output.shp (693 polygons).
The join key is `objectid`: `distcode` is not unique (33 polygons, among
them Palghar, have '#N/A').

Rules (one per source unit and year):
  exact          name equals the boundary distname
  rename         same area, other spelling, a new name or a truncated label
  aggregate_up   the unit lies inside one older polygon; add its counts there
  union_polygons the unit covers two or more polygons; map it on their union
  unallocated    no host polygon is evidenced; list it, never map it

Run:  python -I scripts/observations/crosswalk.py
Writes data/observations/crosswalk/crosswalk.csv and population_check.csv.
Exit code 1 if a check fails. Population ratio flags are warnings only.
"""
import csv
import os
import sys
from collections import defaultdict

import geopandas as gpd
from shapely.geometry import Point

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import observations as obs  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
BOUNDARY = "data/boundaries/india-districts/output.shp"
MALARIA = "data/observations/malaria_ncvbdc_2022_2024.csv"
MALARIA_2025 = "data/observations/malaria_ncvbdc_2025.csv"
OUT_DIR = "data/observations/crosswalk"
FIELDS = ["source_id", "source_state", "unit_type", "source_unit_name", "year",
          "boundary_objectid", "boundary_distcode", "boundary_distname",
          "rule", "evidence"]
GK = "(general knowledge, not from a local file)"
TRUNC = "truncated label in the 2024 sheet; no other 2024 unit has this name"

# ---------------------------------------------------------------- malaria
# source_unit_name -> (boundary distname | tuple for a union | None, rule, evidence)
# A name that equals a boundary distname is `exact` and is not listed here.
MALARIA_RULES = {
    "Jharkhand": {
        "East Singhbum": ("Purbi Singhbhum", "rename", "spelling; Purbi = East"),
        "West Singhbhum": ("Pashchimi Singhbhum", "rename", "spelling; Pashchimi = West"),
        "Koderma": ("Kodarma", "rename", "spelling"),
        "Sahebganj": ("Sahibganj", "rename", "spelling"),
        "Saraikela Kharsawan": ("Saraikela-Kharsawan", "rename", "spelling"),
        "Saraikela": ("Saraikela-Kharsawan", "rename", "short name in 2024; no other 2024 unit has this name"),
    },
    "Kerala": {
        "Thiruvananthapu": ("Thiruvananthapuram", "rename", TRUNC),
    },
    "Madhya Pradesh": {
        "Agar Malwa": ("Shajapur", "aggregate_up", f"Agar Malwa was formed from Shajapur in 2013 {GK}; boundary has no Agar Malwa polygon"),
        "Agar-Malwa": ("Shajapur", "aggregate_up", f"Agar Malwa was formed from Shajapur in 2013 {GK}; boundary has no Agar Malwa polygon"),
        "Niwari": ("Tikamgarh", "aggregate_up", f"Niwari was formed from Tikamgarh in 2018 {GK}; boundary has no Niwari polygon"),
        "Mauganj": ("Rewa", "aggregate_up", f"Mauganj was formed from Rewa in 2023 {GK}; NCVBDC population: Rewa 2023 = 2,929k = Rewa 2024 2,165k + Mauganj 2024 764k"),
        "Narmadapuram": ("Hoshangabad", "rename", f"Hoshangabad district was renamed Narmadapuram in 2022 {GK}"),
        "East Nimar": ("Khandwa (East Nimar)", "rename", "alternative name of Khandwa"),
        "Khandwa (East": ("Khandwa (East Nimar)", "rename", TRUNC),
        "Khargone": ("Khargone (West Nimar)", "rename", "boundary name adds (West Nimar)"),
        "Khargone (West": ("Khargone (West Nimar)", "rename", TRUNC),
        "Narsinghpur": ("Narsimhapur", "rename", "spelling"),
    },
    "Maharashtra": {
        "Mumbai": (("Mumbai", "Mumbai Suburban"), "union_polygons", "one Greater Mumbai unit; NCVBDC population 13,125k (2022) fits Census 2011 Mumbai + Mumbai Suburban = 12,442,373, not Mumbai alone (3,085,411); no Mumbai Suburban row in the source"),
        "Mumbai##": (("Mumbai", "Mumbai Suburban"), "union_polygons", "same unit as 'Mumbai' in 2022-23 (population 13,280k in 2023 and 2024); meaning of ## unknown (no legend in the PDFs)"),
        "Nashik MC#": ("Nagpur", "aggregate_up", "LABEL PROBABLY WRONG: this row is the Nagpur municipal corporation (user decision 12 Nov 2026). Evidence: maharasthra.pdf printed pp. 235-236 give Nagpur corporation cases 3 (2022) and 1 (2023) = this row (no other corporation matches); NCVBDC Nashik row = Nashik district + Nashik corporation of the note (2022: 3 + 4 = 7; 2023: 5 + 0 = 5); supporting, cross-year: NCVBDC Nagpur 2022 2,434k + this row 2,763k = 5,197k vs Nagpur 2024 (one row) 5,198k; with this rule all Maharashtra map units match the note in 2022-2024. Cases and population go to Nagpur"),
        "Pune MC#": ("Pune", "aggregate_up", "municipal corporation inside Pune district; user decision 12 Nov 2026: corporations go into the host district in all years (cases and population). Pune 2022 + Pune MC# 2022 = 11,007k; Pune 2024 = 10,998k (no MC row)"),
        "Pune Mc#": ("Pune", "aggregate_up", "2025 PDF has Pune and Pune Mc# rows; user decision 13 Nov 2026: add cases; use district population only; keep raw populations (DECISIONS.md option 2)"),
        "Nagpur Mc#": ("Nagpur", "aggregate_up", "2025 PDF explicitly names Nagpur Mc#; user decision 13 Nov 2026: add cases; use district population only; keep raw populations (DECISIONS.md option 2)"),
        "Thane Mc#": ("Thane", "aggregate_up", "2025 PDF has Thane and Thane Mc# rows; user decision 13 Nov 2026: add cases; use district population only; keep raw populations (DECISIONS.md option 2)"),
        "Ahmednagar": ("Ahmadnagar", "rename", "spelling"),
        "Ahilyanagar": ("Ahmadnagar", "rename", f"Ahmednagar was renamed Ahilyanagar in 2024 {GK}"),
        "Aurangabad": ("Aurangabad", "exact", "exact name; the district was renamed Chhatrapati Sambhajinagar in 2023"),
        "Chhatrapati": ("Aurangabad", "rename", f"truncated 'Chhatrapati Sambhajinagar'; Aurangabad was renamed in 2023 {GK}; no Aurangabad row in 2024"),
        "Chhatrapati Sambhajinagar": ("Aurangabad", "rename", f"full renamed district label in the 2025 PDF; Aurangabad was renamed Chhatrapati Sambhajinagar {GK}; no other Aurangabad row"),
        "Osmanabad": ("Osmanabad", "exact", "exact name; the district was renamed Dharashiv in 2023"),
        "Dharashiv": ("Osmanabad", "rename", f"Osmanabad was renamed Dharashiv in 2023 {GK}; no Osmanabad row in 2024"),
        "Beed": ("Bid", "rename", "spelling"),
        "Buldhana": ("Buldana", "rename", "spelling"),
        "Gondia": ("Gondiya", "rename", "spelling"),
        "Raigad": ("Raigarh", "rename", "spelling of Raigad (Maharashtra); not Raigarh in Chhattisgarh"),
    },
    "Karnataka": {
        "Bagalkote": ("Bagalkot", "rename", "spelling"),
        "Ballari": ("Bellary", "rename", f"official renaming 2014 {GK}"),
        "Belagavi": ("Belgaum", "rename", f"official renaming 2014 {GK}"),
        "Bengaluru Rural": ("Bangalore Rural", "rename", f"official renaming 2014 {GK}"),
        "Bengaluru Urban": ("Bangalore", "rename", "Bangalore polygon = Bengaluru Urban district; BBMP# is added to the same polygon"),
        "Bengaluru South": ("Ramanagara", "rename", f"Ramanagara district was renamed Bengaluru South {GK}; the 2025 PDF has no Ramanagara row; the boundary uses the older name"),
        "Chamarajanagara": ("Chamarajanagar", "rename", "spelling"),
        "ChikkaBallaPura": ("Chikkaballapura", "rename", "capitals only"),
        "Chikkamagaluru": ("Chikmagalur", "rename", f"official renaming 2014 {GK}"),
        "Dakshina": ("Dakshina Kannada", "rename", TRUNC),
        "Davangere": ("Davanagere", "rename", "spelling"),
        "Kalaburagi": ("Gulbarga", "rename", f"official renaming 2014 {GK}"),
        "Mysuru": ("Mysore", "rename", f"official renaming 2014 {GK}"),
        "Shivamogga": ("Shimoga", "rename", f"official renaming 2014 {GK}"),
        "Tumakuru": ("Tumkur", "rename", f"official renaming 2014 {GK}"),
        "Vijayapura": ("Bijapur", "rename", f"official renaming 2014 {GK}"),
        "Vijayanagar": ("Bellary", "aggregate_up", f"Vijayanagara was formed from Ballari in 2021 {GK}; boundary has no Vijayanagara polygon"),
        "Vijayanagara": ("Bellary", "aggregate_up", f"Vijayanagara was formed from Ballari in 2021 {GK}; boundary has no Vijayanagara polygon"),
        "BBMP#": ("Bangalore", "aggregate_up", "Bruhat Bengaluru Mahanagara Palike lies inside Bengaluru Urban; BBMP + Bengaluru Urban populations do not double (2024: 8,635k + 1,599k = 10,234k; Census 2011 Bangalore 9,621,551). Karnataka 2022-23 populations are flagged (DECISIONS D5)"),
        "A.M.U. Almatti#": (None, "unallocated", "anti-malaria project unit; the PDFs have no footnote that names a host district"),
        "A.M.U. Kembhavi#": (None, "unallocated", "anti-malaria project unit; the PDFs have no footnote that names a host district"),
        "A.M.U. B. Gudi#": (None, "unallocated", "anti-malaria project unit (probably = Bhemarayanagudi of 2022-23; inferred); no footnote names a host district"),
        "Bhemarayanagudi": (None, "unallocated", "anti-malaria project unit (A.M.U. B. Gudi# in 2024; inferred); no footnote names a host district; 2023 population 1,697k is implausible (D5)"),
        "A.M.U.": (None, "unallocated", "unnamed 2024 project unit; population 90k is close to A.M.U. Kembhavi# 2022 (89k), which has no 2024 row (inferred, not proven); no host district evidenced"),
        "U.K.P.N. PURA#": (None, "unallocated", "Upper Krishna Project Narayanpur unit (inferred from name); no footnote names a host district"),
    },
    # Odisha and Chhattisgarh (B2). Spellings only; the boundary names are Orissa / Chhatisgarh.
    "Odisha": {
        "Angul": ("Anugul", "rename", "spelling variant; the boundary file spells it Anugul"),
        "Balasore": ("Baleshwar", "rename", "Balasore and Baleshwar are the same district (general knowledge, not from a local file); no other Balasore or Baleshwar unit"),
        "Boudh": ("Baudh", "rename", "spelling variant; the boundary file spells it Baudh"),
        "Deogarh": ("Debagarh", "rename", "spelling variant; the boundary file spells it Debagarh"),
        "Jajpur": ("Jajapur", "rename", "spelling variant; the boundary file spells it Jajapur"),
        "Keonjhar": ("Kendujhar", "rename", "Keonjhar and Kendujhar are the same district (general knowledge, not from a local file); no other Keonjhar or Kendujhar unit"),
        "Nabarangpur": ("Nabarangapur", "rename", "spelling variant; the boundary file spells it Nabarangapur"),
        "Sonepur": ("Subarnapur", "rename", "Sonepur and Subarnapur are the same district (general knowledge, not from a local file); no other Sonepur or Subarnapur unit"),
    },
    "Chhattisgarh": {
        "Raigarh": (("Raigarh", "Baloda Bazar"), "union_polygons", "Raigarh and Baloda Bazar are one union map unit in all years because Sarangarh-Bilaigarh (2023 onward) took population from both; user decision 22 Nov 2026; keeps population conserved across years"),
        "Baloda Bazar": (("Raigarh", "Baloda Bazar"), "union_polygons", "Raigarh and Baloda Bazar are one union map unit in all years because Sarangarh-Bilaigarh (2023 onward) took population from both; user decision 22 Nov 2026; keeps population conserved across years"),
        "Dantewada": ("Dakshin Bastar Dantewada", "rename", "same district under its shorter name; the boundary file uses the long name"),
        "Dakshin Bastar": ("Dakshin Bastar Dantewada", "rename", f"{TRUNC}; prefix of Dakshin Bastar Dantewada"),
        "Kanker": ("Uttar Bastar Kanker", "rename", "same district under its shorter name; the boundary file uses the long name"),
        "Uttar Bastar": ("Uttar Bastar Kanker", "rename", f"{TRUNC}; prefix of Uttar Bastar Kanker"),
        "Kabirdham": ("Kabeerdham", "rename", "spelling variant; the boundary file spells it Kabeerdham"),
        "Korea": ("Koriya", "rename", "spelling variant; the boundary file spells it Koriya"),
        "Bemetara": ("Bemetra", "rename", "spelling variant; the boundary file spells it Bemetra"),
        "Gariyaband": ("Gariaband", "rename", "spelling variant; the boundary file spells it Gariaband"),
        "RajnandGaon": ("Rajnandgaon", "rename", "capitalisation variant of Rajnandgaon"),
        "Balodabazar-": (("Raigarh", "Baloda Bazar"), "union_polygons", "Raigarh and Baloda Bazar are one union map unit in all years because Sarangarh-Bilaigarh (2023 onward) took population from both; user decision 22 Nov 2026; keeps population conserved across years"),
        "Balodabazar-Bhatapara": (("Raigarh", "Baloda Bazar"), "union_polygons", "Raigarh and Baloda Bazar are one union map unit in all years because Sarangarh-Bilaigarh (2023 onward) took population from both; user decision 22 Nov 2026; keeps population conserved across years"),
        "Balrampur-": ("Balrampur", "rename", f"{TRUNC}; prefix of Balrampur-Ramanujganj (2025 name); the boundary file has Balrampur"),
        "Balrampur-Ramanujganj": ("Balrampur", "rename", "full district name; the boundary file has Balrampur"),
        "Gaurela-Pendra-": ("Bilaspur", "aggregate_up", f"district created after the boundary file was made; no polygon of its own; parent Bilaspur is general knowledge, not from a local file; user decision 22 Nov 2026: add into the parent; population footprint checked against Census 2011"),
        "Gaurela-Pendra-Marwahi": ("Bilaspur", "aggregate_up", f"district created after the boundary file was made; no polygon of its own; parent Bilaspur is general knowledge, not from a local file; user decision 22 Nov 2026: add into the parent; population footprint checked against Census 2011"),
        "Gaurella Pendra Marwahi": ("Bilaspur", "aggregate_up", f"district created after the boundary file was made; no polygon of its own; parent Bilaspur is general knowledge, not from a local file; user decision 22 Nov 2026: add into the parent; population footprint checked against Census 2011"),
        "Sakti": ("Janjgir-Champa", "aggregate_up", f"district created after the boundary file was made; no polygon of its own; parent Janjgir-Champa is general knowledge, not from a local file; user decision 22 Nov 2026: add into the parent; population footprint checked against Census 2011"),
        "Sarangarh-": (("Raigarh", "Baloda Bazar"), "union_polygons", "Sarangarh-Bilaigarh took its population from both Raigarh and Baloda Bazar: Raigarh fell 456k and Baloda Bazar fell 294k from 2022 to 2023, and the new unit has 751k (NCVBDC population columns, thousand persons); user decision 22 Nov 2026: one union map unit Raigarh + Baloda Bazar in all years; the parent districts are general knowledge, not from a local file"),
        "Sarangarh-Bilaigarh": (("Raigarh", "Baloda Bazar"), "union_polygons", "Sarangarh-Bilaigarh took its population from both Raigarh and Baloda Bazar: Raigarh fell 456k and Baloda Bazar fell 294k from 2022 to 2023, and the new unit has 751k (NCVBDC population columns, thousand persons); user decision 22 Nov 2026: one union map unit Raigarh + Baloda Bazar in all years; the parent districts are general knowledge, not from a local file"),
        "Sarangarh Bilaigarh": (("Raigarh", "Baloda Bazar"), "union_polygons", "Sarangarh-Bilaigarh took its population from both Raigarh and Baloda Bazar: Raigarh fell 456k and Baloda Bazar fell 294k from 2022 to 2023, and the new unit has 751k (NCVBDC population columns, thousand persons); user decision 22 Nov 2026: one union map unit Raigarh + Baloda Bazar in all years; the parent districts are general knowledge, not from a local file"),
        "Manendragarh-Chirmiri-": ("Koriya", "aggregate_up", f"district created after the boundary file was made; no polygon of its own; parent Koriya is general knowledge, not from a local file; user decision 22 Nov 2026: add into the parent; population footprint checked against Census 2011"),
        "Manendragarh-Chirmiri-Bharatpur(M C B)": ("Koriya", "aggregate_up", f"district created after the boundary file was made; no polygon of its own; parent Koriya is general knowledge, not from a local file; user decision 22 Nov 2026: add into the parent; population footprint checked against Census 2011"),
        "Manendragarh Chirimiri Bharatpur": ("Koriya", "aggregate_up", f"district created after the boundary file was made; no polygon of its own; parent Koriya is general knowledge, not from a local file; user decision 22 Nov 2026: add into the parent; population footprint checked against Census 2011"),
        "Mohla-Manpur-Ambagarh": ("Rajnandgaon", "aggregate_up", f"district created after the boundary file was made; no polygon of its own; parent Rajnandgaon is general knowledge, not from a local file; user decision 22 Nov 2026: add into the parent; population footprint checked against Census 2011"),
        "Mohla-Manpur-Ambagarh Chouki": ("Rajnandgaon", "aggregate_up", f"district created after the boundary file was made; no polygon of its own; parent Rajnandgaon is general knowledge, not from a local file; user decision 22 Nov 2026: add into the parent; population footprint checked against Census 2011"),
        "Mohla Manpur Ambagarh Chouki": ("Rajnandgaon", "aggregate_up", f"district created after the boundary file was made; no polygon of its own; parent Rajnandgaon is general knowledge, not from a local file; user decision 22 Nov 2026: add into the parent; population footprint checked against Census 2011"),
        "Khairagarh-Chhuikhadan-": ("Rajnandgaon", "aggregate_up", f"district created after the boundary file was made; no polygon of its own; parent Rajnandgaon is general knowledge, not from a local file; user decision 22 Nov 2026: add into the parent; population footprint checked against Census 2011"),
        "Khairagarh-Chhuikhadan-Gandai": ("Rajnandgaon", "aggregate_up", f"district created after the boundary file was made; no polygon of its own; parent Rajnandgaon is general knowledge, not from a local file; user decision 22 Nov 2026: add into the parent; population footprint checked against Census 2011"),
        "Khairgarh Chhuikhadan Gandai": ("Rajnandgaon", "aggregate_up", f"district created after the boundary file was made; no polygon of its own; parent Rajnandgaon is general knowledge, not from a local file; user decision 22 Nov 2026: add into the parent; population footprint checked against Census 2011"),
    },
    # Gujarat, Mizoram and Tripura (B8). output.shp uses the same state names as the NCVBDC tables.
    "Gujarat": {
        "Ahmedabad": ("Ahmadabad", "rename", "spelling variant; the boundary file spells it Ahmadabad"),
        "Arvalli": ("Aravali", "rename", "spelling variant; the boundary file spells it Aravali"),
        "Botad": ("Batod", "rename", "spelling variant; the boundary file spells it Batod"),
        "Chhotaudepur": ("Chhota Udaipur", "rename", "spelling variant; the boundary file spells it Chhota Udaipur"),
        "Dahod": ("Dohad", "rename", "spelling variant; the boundary file spells it Dohad"),
        "Dang": ("The Dangs", "rename", "spelling variant; the boundary file spells it The Dangs"),
        "Dangs": ("The Dangs", "rename", "spelling variant; the boundary file spells it The Dangs"),
        "Devbhumi": ("Devbhumi Dwarka", "rename", "truncated label in the 2024 sheet; no other 2024 unit has this prefix; prefix of Devbhumi Dwarka"),
        "Ahmadabad MC#": ("Ahmadabad", "aggregate_up", "municipal corporation inside the Ahmadabad district (host from general knowledge, not from a local file); the district row appears to exclude the city, since district + corporation population is 0.64 to 1.4 times Census 2011 of the polygon (population_check.csv); user decision 22 Nov 2026: add cases and population into the host district"),
        "Ahmedabad Mc#": ("Ahmadabad", "aggregate_up", "municipal corporation inside the Ahmadabad district (host from general knowledge, not from a local file); the district row appears to exclude the city, since district + corporation population is 0.64 to 1.4 times Census 2011 of the polygon (population_check.csv); user decision 22 Nov 2026: add cases and population into the host district"),
        "Bhavnagar MC#": ("Bhavnagar", "aggregate_up", "municipal corporation inside the Bhavnagar district (host from general knowledge, not from a local file); the district row appears to exclude the city, since district + corporation population is 0.64 to 1.4 times Census 2011 of the polygon (population_check.csv); user decision 22 Nov 2026: add cases and population into the host district"),
        "Bhavnagar Mc#": ("Bhavnagar", "aggregate_up", "municipal corporation inside the Bhavnagar district (host from general knowledge, not from a local file); the district row appears to exclude the city, since district + corporation population is 0.64 to 1.4 times Census 2011 of the polygon (population_check.csv); user decision 22 Nov 2026: add cases and population into the host district"),
        "Gandhinagar MC#": ("Gandhinagar", "aggregate_up", "municipal corporation inside the Gandhinagar district (host from general knowledge, not from a local file); the district row appears to exclude the city, since district + corporation population is 0.64 to 1.4 times Census 2011 of the polygon (population_check.csv); user decision 22 Nov 2026: add cases and population into the host district"),
        "Gandhinagar Mc#": ("Gandhinagar", "aggregate_up", "municipal corporation inside the Gandhinagar district (host from general knowledge, not from a local file); the district row appears to exclude the city, since district + corporation population is 0.64 to 1.4 times Census 2011 of the polygon (population_check.csv); user decision 22 Nov 2026: add cases and population into the host district"),
        "Jamnagar MC#": ("Jamnagar", "aggregate_up", "municipal corporation inside the Jamnagar district (host from general knowledge, not from a local file); the district row appears to exclude the city, since district + corporation population is 0.64 to 1.4 times Census 2011 of the polygon (population_check.csv); user decision 22 Nov 2026: add cases and population into the host district"),
        "Jamnagar Mc#": ("Jamnagar", "aggregate_up", "municipal corporation inside the Jamnagar district (host from general knowledge, not from a local file); the district row appears to exclude the city, since district + corporation population is 0.64 to 1.4 times Census 2011 of the polygon (population_check.csv); user decision 22 Nov 2026: add cases and population into the host district"),
        "Junagadh MC#": ("Junagadh", "aggregate_up", "municipal corporation inside the Junagadh district (host from general knowledge, not from a local file); the district row appears to exclude the city, since district + corporation population is 0.64 to 1.4 times Census 2011 of the polygon (population_check.csv); user decision 22 Nov 2026: add cases and population into the host district"),
        "Junagadh Mc#": ("Junagadh", "aggregate_up", "municipal corporation inside the Junagadh district (host from general knowledge, not from a local file); the district row appears to exclude the city, since district + corporation population is 0.64 to 1.4 times Census 2011 of the polygon (population_check.csv); user decision 22 Nov 2026: add cases and population into the host district"),
        "Rajkot MC#": ("Rajkot", "aggregate_up", "municipal corporation inside the Rajkot district (host from general knowledge, not from a local file); the district row appears to exclude the city, since district + corporation population is 0.64 to 1.4 times Census 2011 of the polygon (population_check.csv); user decision 22 Nov 2026: add cases and population into the host district"),
        "Rajkot Mc#": ("Rajkot", "aggregate_up", "municipal corporation inside the Rajkot district (host from general knowledge, not from a local file); the district row appears to exclude the city, since district + corporation population is 0.64 to 1.4 times Census 2011 of the polygon (population_check.csv); user decision 22 Nov 2026: add cases and population into the host district"),
        "Surat MC#": ("Surat", "aggregate_up", "municipal corporation inside the Surat district (host from general knowledge, not from a local file); the district row appears to exclude the city, since district + corporation population is 0.64 to 1.4 times Census 2011 of the polygon (population_check.csv); user decision 22 Nov 2026: add cases and population into the host district"),
        "Surat Mc#": ("Surat", "aggregate_up", "municipal corporation inside the Surat district (host from general knowledge, not from a local file); the district row appears to exclude the city, since district + corporation population is 0.64 to 1.4 times Census 2011 of the polygon (population_check.csv); user decision 22 Nov 2026: add cases and population into the host district"),
        "Vadodara MC#": ("Vadodara", "aggregate_up", "municipal corporation inside the Vadodara district (host from general knowledge, not from a local file); the district row appears to exclude the city, since district + corporation population is 0.64 to 1.4 times Census 2011 of the polygon (population_check.csv); user decision 22 Nov 2026: add cases and population into the host district"),
        "Vadodara Mc#": ("Vadodara", "aggregate_up", "municipal corporation inside the Vadodara district (host from general knowledge, not from a local file); the district row appears to exclude the city, since district + corporation population is 0.64 to 1.4 times Census 2011 of the polygon (population_check.csv); user decision 22 Nov 2026: add cases and population into the host district"),
    },
    "Mizoram": {
        "Siaha": ("Saiha", "rename", "spelling variant; the boundary file spells it Saiha"),
        "Aizawl West#": ("Aizawl", "aggregate_up", "Aizawl + Aizawl West# population is 1.17 times Census 2011 of Aizawl, Aizawl alone 0.69 (2022; population_check.csv); no footnote text found for #; user decision 22 Nov 2026: add into Aizawl"),
        "Saitual": ("Aizawl", "aggregate_up", "district created after the boundary file was made; no polygon; parent from general knowledge, not from a local file; user decision 22 Nov 2026: add into the parent; Aizawl 2024 + Aizawl West# 2024 against Aizawl 2025 + Saitual 2025 differ by about 20k"),
        "Hnahthial": ("Lunglei", "aggregate_up", "district created after the boundary file was made; no polygon; parent from general knowledge, not from a local file; user decision 22 Nov 2026: add into the parent; Lunglei 2024 equals Lunglei 2025 + Hnahthial 2025 (175k and 143k + 31k)"),
        "Khawzawl": ("Champhai", "aggregate_up", "district created after the boundary file was made; no polygon; parent from general knowledge, not from a local file; user decision 22 Nov 2026: add into the parent; Champhai 2024 (145k) exceeds Champhai 2025 + Khawzawl 2025 (87k + 40k) by 18k, unexplained"),
    },
    "Tripura": {
        "Sepahijala": ("Sipahijula", "rename", "spelling variant; the boundary file spells it Sipahijula"),
        "Unakoti": ("Unokoti", "rename", "spelling variant; the boundary file spells it Unokoti"),
    },
}

# ------------------------------------------- Maharashtra corporations (MH-DC)
MH_SOURCE_ID = "mh_phd_comprehensive_note_2025"  # as in STATE_COVERAGE.csv
MH_YEARS = (2021, 2022, 2023, 2024)
MH_PAGES = "data/disease-reports/maharasthra.pdf, Corporation wise Dengue Cases (printed p. 245) and Corporation wise Chikungunya Cases (printed p. 248)"
CENSUS_TABLE = "listed under {} in the same PDF, 'District & Corporation wise population', Census 2011 (printed pp. 3-4)"
# (names as printed: dengue table, then chikungunya table if different),
# host distname or tuple, census-table host, approximate city-centre lon/lat
MH_CORPS = [
    (("Gr. Mumbai",), ("Mumbai", "Mumbai Suburban"), "Br.Mumbai (12,442,373 = boundary Mumbai 3,085,411 + Mumbai Suburban 9,356,962)", (72.85, 19.12)),
    (("Navi Mumbai",), "Thane", "Thane (New Mumbai Corporation)", (73.00, 19.08)),
    (("Thane",), "Thane", "Thane (Thane Corporation)", (72.97, 19.20)),
    (("Kalyan",), "Thane", "Thane (Kalyan Corporation)", (73.13, 19.24)),
    (("Ulhasnagar",), "Thane", "Thane (Ulhasnagar Corporation)", (73.16, 19.22)),
    (("Meera - Bhaindar", "Meera Bhainder"), "Thane", "Thane (M.Bhaindar Corporation)", (72.85, 19.29)),
    (("Bhiwandi",), "Thane", "Thane (Bhivandi Corporation)", (73.06, 19.30)),
    (("Vasai Virar", "Vasai - Vairr"), "Palghar", "Thane (Vasai Virar Corporation), before Palghar was split from Thane in 2014 (same PDF, printed p. 2); the boundary Thane and Palghar polygons do not overlap", (72.81, 19.46)),
    (("Panwel", "Panvel Corp."), "Raigarh", None, (73.11, 18.99)),
    (("Nashik",), "Nashik", "Nashik (Nashik Corporation)", (73.79, 20.00)),
    (("Malegaon",), "Nashik", "Nashik (Malegaon Corporation)", (74.53, 20.55)),
    (("Dhule",), "Dhule", "Dhule", (74.78, 20.90)),
    (("Jalgaon",), "Jalgaon", "Jalgaon", (75.56, 21.00)),
    (("Ahmednagar",), "Ahmadnagar", "A'nagar (A'nagar corporation)", (74.74, 19.09)),
    (("PCMC",), "Pune", "Pune (Pimpri-Chinchwad corp.)", (73.80, 18.63)),
    (("PMC",), "Pune", "Pune (Pune Corporation)", (73.86, 18.52)),
    (("Solapur",), "Solapur", "Solapur", (75.91, 17.66)),
    (("Kolhapur",), "Kolhapur", "Kolhapur", (74.24, 16.70)),
    (("Sangli, Miraj", "Sangli,Miraj"), "Sangli", "Sangli (Sangli Corporation)", (74.58, 16.85)),
    (("Aurangabad",), "Aurangabad", "Aurangabad", (75.34, 19.88)),
    (("Parbhani",), "Parbhani", "Parbhani", (76.77, 19.27)),
    (("Latur",), "Latur", "Latur", (76.56, 18.40)),
    (("Nanded-Waghala",), "Nanded", "Nanded (Nanded Corporation)", (77.31, 19.15)),
    (("Akola",), "Akola", "Akola", (77.00, 20.70)),
    (("Amravati",), "Amravati", "Amravati", (77.75, 20.93)),
    (("Nagpur",), "Nagpur", "Nagpur", (79.09, 21.15)),
    (("Chandrapur",), "Chandrapur", "Chandrapur", (79.30, 19.95)),
]
PANVEL_NOTE = "not in the Census 2011 table; 'Panvel (2016)' is named as a new corporation in the same PDF (printed p. 4)"
# District rows of the same note: same 34 names in both tables. The rows
# exclude the corporations (District Total + Corporation Total = State Total).
MH_DISTRICT_PAGES = "data/disease-reports/maharasthra.pdf, District wise Dengue Cases (printed p. 244) and District wise Chikungunya Cases (printed p. 247)"
MH_DISTRICTS = [
    "Thane", "Palghar", "Raigad", "Nashik", "Dhule", "Nandurbar", "Jalgaon",
    "Ahmednagar", "Pune", "Solapur", "Satara", "Kolhapur", "Sangli",
    "Sindhudurg", "Ratnagiri", "Aurangabad", "Jalna", "Parbhani", "Hingoli",
    "Latur", "Osmanabad", "Beed", "Nanded", "Akola", "Washim", "Amravati",
    "Buldhana", "Yeotmal", "Nagpur", "Wardha", "Bhandara", "Gondia",
    "Chandrapur", "Gadchiroli",
]
MH_DISTRICT_RENAMES = {"Raigad": "Raigarh", "Ahmednagar": "Ahmadnagar", "Beed": "Bid",
                       "Buldhana": "Buldana", "Gondia": "Gondiya", "Yeotmal": "Yavatmal"}

# Polygons with no data need a stated reason here (state -> distname -> reason).
NO_DATA_REASONS = {}
# Census 2011 attributes that do not match the polygon: Thane has the
# pre-2014 population (incl. Palghar) and Palghar has none. Compare them as one.
CENSUS_GROUPS = {("Maharashtra", "Thane"): "Thane+Palghar", ("Maharashtra", "Palghar"): "Thane+Palghar"}
RATIO_RANGE = (0.9, 1.6)  # NCVBDC population / Census 2011, outside = review
CENSUS_UNAVAILABLE = "census_unavailable"


# State names that differ between the NCVBDC tables and output.shp (B2).
BOUNDARY_STATE = {"Odisha": "Orissa", "Chhattisgarh": "Chhatisgarh"}
SOURCE_STATE = {v: k for k, v in BOUNDARY_STATE.items()}


def load_boundary():
    g = gpd.read_file(os.path.join(ROOT, BOUNDARY))
    g["objectid"] = g["objectid"].astype(int).astype(str)
    return g


def target(g, state, names):
    """Resolve one distname or a tuple of distnames to boundary fields."""
    names = (names,) if isinstance(names, str) else names
    rows = []
    for n in names:
        hit = g[(g.statename == BOUNDARY_STATE.get(state, state)) & (g.distname == n)]
        if len(hit) != 1:
            raise SystemExit(f"boundary: {state}/{n}: {len(hit)} polygons (need 1)")
        rows.append(hit.iloc[0])
    return {"boundary_objectid": ";".join(r.objectid for r in rows),
            "boundary_distcode": ";".join(r.distcode for r in rows),
            "boundary_distname": ";".join(r.distname for r in rows)}


def malaria_rows(g, units):
    """units: (source_id, state, unit_type, name, year) from the observation table."""
    out = []
    for source_id, state, unit_type, name, year in sorted(units):
        rule = MALARIA_RULES.get(state, {}).get(name)
        if rule is None:
            if ((g.statename == BOUNDARY_STATE.get(state, state)) & (g.distname == name)).sum() != 1:
                continue  # no entry: check_join reports it
            rule = (name, "exact", "exact name")
        dist, kind, evidence = rule
        if year == "2025" and state == "Karnataka" and name == "Bengaluru Urban":
            evidence = ("Bangalore polygon = Bengaluru Urban; the 2025 PDF has no separate BBMP# row; "
                        "population footprint is flagged and API is unvalidated under D5")
        if year == "2025" and state == "Maharashtra" and name == "Mumbai##":
            evidence = ("one Greater Mumbai reporting unit; no Mumbai Suburban row; reuse the earlier union; "
                        "meaning of ## remains unknown (no PDF legend)")
        row = {"source_id": source_id, "source_state": state, "unit_type": unit_type,
               "source_unit_name": name, "year": year, "rule": kind,
               "evidence": f"NCVBDC malaria {year} {'PDF' if year == '2025' else 'sheet'}; {evidence}"}
        row.update(target(g, state, dist) if dist else
                   {"boundary_objectid": "", "boundary_distcode": "", "boundary_distname": ""})
        out.append(row)
    return out


def mh_corp_rows(g):
    out, point_errors = [], []
    for names, host, census, (x, y) in MH_CORPS:
        t = target(g, "Maharashtra", host)
        hit = g[(g.statename == "Maharashtra") & g.contains(Point(x, y))]
        if len(hit) != 1 or hit.iloc[0].objectid not in t["boundary_objectid"].split(";"):
            point_errors.append(f"{names[0]}: point ({x}, {y}) in {hit.distname.tolist()}, host {host}")
        rule = "union_polygons" if isinstance(host, tuple) else "aggregate_up"
        where = CENSUS_TABLE.format(census) if census else PANVEL_NOTE
        evidence = (f"{MH_PAGES}; {where}; city centre ({x}, {y}) {GK} lies in "
                    f"polygon {hit.distname.tolist()[0] if len(hit) else 'none'}; "
                    "user decision 12 Nov 2026: corporations go into the host district")
        for name in names:
            for year in MH_YEARS:
                out.append({"source_id": MH_SOURCE_ID, "source_state": "Maharashtra",
                            "unit_type": "special_unit", "source_unit_name": name,
                            "year": str(year), "rule": rule, "evidence": evidence, **t})
    return out, point_errors


def mh_district_rows(g):
    out = []
    for name in MH_DISTRICTS:
        dist = MH_DISTRICT_RENAMES.get(name, name)
        rule, why = ("rename", "spelling") if dist != name else ("exact", "exact name")
        for year in MH_YEARS:
            out.append({"source_id": MH_SOURCE_ID, "source_state": "Maharashtra",
                        "unit_type": "district", "source_unit_name": name, "year": str(year),
                        "rule": rule, "evidence": f"{MH_DISTRICT_PAGES}; {why}; the row excludes the corporations",
                        **target(g, "Maharashtra", dist)})
    return out


def map_units(g, state, crosswalk_targets):
    """Boundary map-unit ids for one state: polygon objectids, with polygons
    in a used union replaced by the union id."""
    ids = set(g[g.statename == BOUNDARY_STATE.get(state, state)].objectid)
    for t in crosswalk_targets:
        parts = t.split(";")
        if len(parts) > 1:
            ids -= set(parts)
            ids.add(t)
    return ids


def check_malaria(g, table, xw, source_mismatches=None):
    # Import at call time: the layer builder imports this module for boundaries.
    # Reuse its single unit conversion and the approved denominator exception.
    from build_malaria_layers import denominator_units, population_000
    errors, warnings, ratio_rows = [], [], []
    by_group = defaultdict(list)
    for r in table:
        by_group[(r["source_id"], r["state"], r["period_start"][:4])].append(r)
    xw_by = {(r["source_id"], r["source_state"], r["source_unit_name"]): r for r in xw}
    census = {r.objectid: r.totalpopul for r in g.itertuples()}
    names = {r.objectid: r.distname for r in g.itertuples()}
    for (sid, state, year), rows in sorted(by_group.items()):
        units = [r for r in rows if r["unit_type"] != obs.TOTAL_TYPE]
        printed = [r for r in rows if r["unit_type"] == obs.TOTAL_TYPE][0]
        unit_names = [u["source_unit_name"] for u in units]
        if len(set(unit_names)) != len(unit_names):
            errors.append(f"{sid} {state}: duplicate unit names")
        cw = {n: xw_by[(sid, state, n)]["boundary_objectid"]
              for n in unit_names if (sid, state, n) in xw_by}
        boundary = map_units(g, state, cw.values())
        owners = {}
        for mu in set(cw.values()) - {""}:
            for polygon in mu.split(";"):
                if polygon in owners and owners[polygon] != mu:
                    errors.append(f"{sid} {state}: polygon {polygon} occurs in overlapping map units")
                owners[polygon] = mu
        no_entry, bad, unused = obs.check_join(unit_names, boundary, cw)
        errors += [f"{sid} {state}: no crosswalk entry for {n!r}" for n in no_entry]
        errors += [f"{sid} {state}: target {b} not a map unit" for b in bad]
        for b in unused:
            reason = NO_DATA_REASONS.get(state, {}).get(names.get(b, b))
            if not reason:
                errors.append(f"{sid} {state}: polygon {names.get(b, b)} ({b}) gets no data and has no stated reason")
        # aggregate cases and population the same way; totals must be kept
        agg = defaultdict(lambda: defaultdict(int))
        for u in units:
            key = cw.get(u["source_unit_name"]) or "unallocated"
            agg[key]["n"] += 1
            for f in ("total_cases", "indigenous_cases", "imported_cases", "tests_examined", "population"):
                if u[f] == "":
                    agg[key][f + "_blank"] += 1
                else:
                    agg[key][f] += int(u[f])
        fields = ("total_cases", "indigenous_cases", "imported_cases", "tests_examined", "population")
        sums = {f: None if any(a[f + "_blank"] for a in agg.values()) else
                sum(a[f] for a in agg.values()) for f in fields}
        for f in fields:
            s = sum(a[f] for a in agg.values())
            if any(a[f + "_blank"] for a in agg.values()):
                errors.append(f"{sid} {state} {f}: blank unit value; sum unknown")
            elif printed[f] == "":
                errors.append(f"{sid} {state} {f}: printed total blank; cannot check")
            elif s != int(printed[f]):
                message = f"{sid} {state} {f}: aggregated {s} != printed {printed[f]}"
                if obs.state_total_status(printed, sums, f) == "SOURCE_MISMATCH":
                    if source_mismatches is not None:
                        source_mismatches.append(message)
                    else:
                        errors.append(message)
                else:
                    errors.append(message)
        # population footprint check against Census 2011 of the polygon(s)
        denom = defaultdict(list)
        for u in denominator_units(units, state, year):
            denom[cw.get(u["source_unit_name"]) or "unallocated"].append(u)
        grouped = defaultdict(lambda: [0, 0.0, [], 0, True])
        for mu, a in agg.items():
            if mu == "unallocated":
                continue
            label = ";".join(names[o] for o in mu.split(";"))
            gkey = CENSUS_GROUPS.get((state, label), label)
            values = [population_000(u["population"], u["population_unit"]) for u in denom[mu]]
            pop = None if None in values else sum(values)
            previous = grouped[gkey][0]
            grouped[gkey][0] = None if pop is None or previous is None else previous + pop
            census_values = [census[o] for o in mu.split(";")]
            valid_census = [value for value in census_values if value > 0]
            grouped[gkey][1] += sum(valid_census)
            # Thane's reported Census value includes Palghar by design.
            if (state, label) not in CENSUS_GROUPS and len(valid_census) < len(census_values):
                grouped[gkey][4] = False
            grouped[gkey][2].append(mu)
            grouped[gkey][3] += a["n"]
        for label, (pop, c2011, mus, n, census_complete) in sorted(grouped.items()):
            census_available = census_complete and c2011 > 0
            ratio = pop * 1000 / c2011 if pop is not None and census_available else None
            if pop is None or pop <= 0 or (ratio is not None and not RATIO_RANGE[0] <= ratio <= RATIO_RANGE[1]):
                flag = "review"
            else:
                flag = "" if census_available else CENSUS_UNAVAILABLE
            ratio_rows.append({"state": state, "year": year, "map_unit": label,
                               "boundary_objectid": "|".join(mus), "source_units": n,
                               "ncvbdc_population_000": "" if pop is None else pop,
                               "census2011_population": int(c2011) if census_available else "",
                               "ratio": f"{ratio:.2f}" if ratio is not None else "", "flag": flag})
            if flag == "review":
                warnings.append(f"{state} {year} {label}: NCVBDC {pop}k / Census 2011 {int(c2011)} = " +
                                (f"{ratio:.2f}" if ratio is not None else "unknown"))
        un = agg.get("unallocated")
        if un:
            warnings.append(f"{state} {year}: {un['n']} unallocated units, {un['total_cases']} cases, {un['population']}k population")
    return errors, warnings, ratio_rows


def check_mh(g, xw):
    """Two-way join for each table (dengue, chikungunya) and year of the
    Maharashtra note: 34 district rows + 27 corporation rows."""
    errors = []
    names = {r.objectid: r.distname for r in g.itertuples()}
    if len(MH_DISTRICTS) != 34:
        errors.append(f"{len(MH_DISTRICTS)} district names (printed tables have 34)")
    for table, i in (("dengue", 0), ("chikungunya", -1)):
        corps = [c[0][i] for c in MH_CORPS]
        if len(corps) != 27:
            errors.append(f"{table}: {len(corps)} corporations (printed table has 27)")
        units = [("district", n) for n in MH_DISTRICTS] + [("special_unit", n) for n in corps]
        for y in MH_YEARS:
            cw = {(r["unit_type"], r["source_unit_name"]): r["boundary_objectid"] for r in xw
                  if r["source_id"] == MH_SOURCE_ID and r["year"] == str(y)}
            boundary = map_units(g, "Maharashtra", {cw[u] for u in units if u in cw})
            no_entry, bad, unused = obs.check_join(units, boundary, cw)
            errors += [f"MH {table} {y}: no entry for {u}" for u in no_entry]
            errors += [f"MH {table} {y}: target {b} not a map unit" for b in bad]
            errors += [f"MH {table} {y}: polygon {names.get(b, b)} gets no data" for b in unused]
    return errors


def write_csv(path, fields, rows):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)


def main():
    os.chdir(ROOT)
    g = load_boundary()
    table = obs.read(MALARIA) + obs.read(MALARIA_2025)
    units = {(r["source_id"], r["state"], r["unit_type"], r["source_unit_name"], r["period_start"][:4])
             for r in table if r["unit_type"] != obs.TOTAL_TYPE}
    mal = malaria_rows(g, units)
    corps, point_errors = mh_corp_rows(g)
    corps += mh_district_rows(g)
    # Keep the complete old output as a prefix. Only append the new year.
    xw = [r for r in mal if r["year"] != "2025"] + corps + [r for r in mal if r["year"] == "2025"]
    keys = [(r["source_id"], r["source_state"], r["unit_type"], r["source_unit_name"], r["year"]) for r in xw]
    dup = len(keys) - len(set(keys))

    source_mismatches = []
    errors, warnings, ratio_rows = check_malaria(g, table, mal, source_mismatches)
    results = [
        ("crosswalk key unique", [f"{dup} duplicate keys"] if dup else []),
        ("malaria: two-way join, no-data reasons, totals kept after aggregation", errors),
        ("MH note (dengue, chikungunya): two-way join, 34 districts + 27 corporations", check_mh(g, corps)),
        ("MH corporations: city centre lies in the host polygon", point_errors),
    ]
    os.makedirs(OUT_DIR, exist_ok=True)
    write_csv(os.path.join(OUT_DIR, "crosswalk.csv"), FIELDS, xw)
    write_csv(os.path.join(OUT_DIR, "population_check.csv"),
              ["state", "year", "map_unit", "boundary_objectid", "source_units",
               "ncvbdc_population_000", "census2011_population", "ratio", "flag"], ratio_rows)
    rules = defaultdict(int)
    for r in xw:
        rules[(r["source_id"][:4], r["rule"])] += 1
    print(f"crosswalk.csv: {len(xw)} rows ({len(mal)} malaria, {len(corps)} Maharashtra note)")
    print("  rules:", dict(sorted(rules.items())))
    failed = False
    for name, errs in results:
        status = "FAIL" if errs else "SOURCE_MISMATCH" if errs is errors and source_mismatches else "PASS"
        print(f"  {status}  {name}")
        for e in errs[:30]:
            print(f"        {e}")
        failed |= bool(errs)
    for message in source_mismatches:
        print("  SOURCE_MISMATCH", message)
    if source_mismatches and not errors:
        print("  PASS  total_cases: mapped + unallocated equal printed state totals")
    print(f"  WARN  {len(warnings)} items to review (population ratio outside {RATIO_RANGE}, unallocated units):")
    for w in warnings:
        print(f"        {w}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
