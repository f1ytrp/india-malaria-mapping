"""KER-DATA: check the retained 2024 Kerala PDF without changing its draft.

Use system Python. Each pdftotext call reads exactly one PDF page.
Build into a new directory, or use --check to verify saved outputs.
"""
import argparse
import csv
import hashlib
import io
import json
from pathlib import Path
import re
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
import observations as obs  # noqa: E402

PDF = "docs/reports/IDSP-Annual-Data-2024.pdf"
PDF_HASH = "cfccec0cb19f473d3678e045cdbdf4ca61830b9cadadc9f3e82d57caf14e1c92"
DRAFT = "data/retrieval-2026-11-06/kerala_2024_district_counts.csv"
NC_PDF = "data/disease-reports/Malaria-Annual-Report-2024.pdf"
NC_TABLE = "data/observations/malaria_ncvbdc_2022_2024.csv"
BOUNDARY = "data/boundaries/india-districts/output.shp"
OUT = ROOT / "data/observations/kerala"
SOURCE_ID = "kerala_dhs_2024"
MALARIA_NOTE = ("Source difference unresolved: DHS annual/district total 952; "
                "NCVBDC annual total 954; DHS monthly table total 948. "
                "Keep each printed value. The reason is not established.")
RATE_NOTE = ("Denominator: NCVBDC malaria report 2024 district population, "
             "checked against PDF page index 5; thousands converted to persons. "
             "Same 14 district polygons. This is not a DHS population estimate.")

# The PDF headings remain the source names. Only these two need more than a
# change of case. The existing GEO-01 crosswalk confirms the Trivandrum host.
DISTRICTS = (
    ("TRIVANDRUM", "Thiruvananthapuram", "Trivandrum is the earlier name; GEO-01 maps the NCVBDC label Thiruvananthapu to this same district"),
    ("KOLLAM", "Kollam", "same district name, case only"),
    ("PATHANAMTHITTA", "Pathanamthitta", "same district name, case only"),
    ("IDUKKI", "Idukki", "same district name, case only"),
    ("KOTTAYAM", "Kottayam", "same district name, case only"),
    ("ALAPPUZHA", "Alappuzha", "same district name, case only"),
    ("ERNAKULAM", "Ernakulam", "same district name, case only"),
    ("THRISSUR", "Thrissur", "same district name, case only"),
    ("PALAKKAD", "Palakkad", "same district name, case only"),
    ("MALAPPURAM", "Malappuram", "same district name, case only"),
    ("KOZHIKKODE", "Kozhikode", "same district name, case only"),
    ("WAYANAD", "Wayanad", "same district name, case only"),
    ("KANNUR", "Kannur", "same district name, case only"),
    ("KASARAGODE", "Kasaragod", "spelling variant; NCVBDC and the polygon both use Kasaragod"),
)
CATEGORIES = (
    ("dengue_confirmed", "dengue", "confirmed", "Dengue Fever: Confirmed"),
    ("dengue_probable", "dengue", "probable", "Dengue Fever: Probable"),
    ("malaria", "malaria", "reported total (DHS; origin not split)", "Malaria"),
    ("chikungunya", "chikungunya", "reported (monthly header: Con:CG)", "Chikungunya"),
)


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read_csv(path):
    with Path(path).open(newline="", encoding="utf-8") as stream:
        return list(csv.DictReader(stream))


def csv_bytes(rows, fields=None):
    stream = io.StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=fields or list(rows[0]))
    writer.writeheader()
    writer.writerows(rows)
    return stream.getvalue().encode("utf-8")


def page_text(path, page):
    return subprocess.check_output(
        ["pdftotext", "-layout", "-f", str(page), "-l", str(page), str(path), "-"],
        text=True,
    )


def parse_count(value):
    """An empty PDF cell stays missing. A printed zero stays zero."""
    if value is None or not value.strip():
        return None
    if not re.fullmatch(r"\d+", value.strip()):
        raise ValueError(f"Unclear count cell: {value!r}")
    return int(value)


def category_row(text, label):
    candidates = [line for line in text.splitlines()
                  if re.match(r"\s*\d+\s+" + re.escape(label) + r"\s", line)]
    if len(candidates) != 1:
        raise ValueError(f"Need one source line for {label!r}, found {len(candidates)}")
    line = candidates[0]
    match = re.fullmatch(r"\s*(\d+)\s+" + re.escape(label) + r"\s+(\d+)\s+(\d+)\s*", line)
    if not match:
        # Do not collapse a blank case/death cell and read the other as zero.
        raise ValueError(f"Missing or unclear case/death cell: {line!r}")
    return {"cases": parse_count(match[2]), "deaths": parse_count(match[3]),
            "source_row": match[1], "source_line": line}


def load_boundary():
    import geopandas as gpd
    boundary = gpd.read_file(ROOT / BOUNDARY)
    boundary = boundary[boundary.statename == "Kerala"].copy()
    boundary["objectid"] = boundary.objectid.astype(int).astype(str)
    if (len(boundary) != 14 or not boundary.objectid.is_unique or
            not boundary.distname.is_unique or not boundary.is_valid.all() or
            boundary.geometry.is_empty.any() or boundary.crs.to_epsg() != 4326):
        raise ValueError("Kerala boundary count, keys, geometry or CRS failed")
    return boundary


def checked_population(boundary):
    """Read POP. IN (000'S), then verify every value against the S02 table.

    The hash in the output records this auxiliary PDF. Its page has one
    population, six testing fields, three seven-field case groups, six rates,
    RT and two deaths = 37 numeric columns. Check each case-group total too.
    """
    text = page_text(ROOT / NC_PDF, 5)
    for header in ["POP. IN", "(000'S)", "DISTRICT", "Total Cases (Indigenous + Non indigenous)"]:
        if header not in text:
            raise ValueError(f"NCVBDC population header changed: {header}")
    table = [r for r in read_csv(ROOT / NC_TABLE)
             if r["state"] == "Kerala" and r["period_start"] == "2024-01-01"]
    if len(table) != 15:
        raise ValueError("Need 14 NCVBDC district rows and one printed total")
    result = []
    evidence = []
    for line in text.splitlines():
        match = re.fullmatch(r"\s*(?:(\d+)\s+Kerala\s+(.+?)|Kerala (Total))\s+(\d+)\s+(.+?)\s*", line)
        if not match:
            continue
        name = match[2] or "Kerala Total (printed)"
        numbers = [match[4], *match[5].split()]
        if len(numbers) != 37 or not all(re.fullmatch(r"\d+(?:\.\d+)?", n) for n in numbers):
            raise ValueError(f"NCVBDC column count/type changed: {name}")
        for start, total in [(7, 13), (14, 20), (21, 27)]:
            if sum(int(n) for n in numbers[start:total]) != int(numbers[total]):
                raise ValueError(f"NCVBDC species arithmetic failed: {name}")
        hits = [r for r in table if r["source_unit_name"] == name]
        if len(hits) != 1:
            raise ValueError(f"NCVBDC source table has {len(hits)} matches: {name}")
        source = hits[0]
        if (source["population"] != numbers[0] or source["total_cases"] != numbers[27]
                or source["population_unit"] != "thousand persons"):
            raise ValueError(f"NCVBDC PDF/table population or cases differ: {name}")
        is_total = source["unit_type"] == "state_total"
        boundary_name = "Thiruvananthapuram" if name == "Thiruvananthapu" else name
        b = boundary[boundary.distname == boundary_name]
        if not is_total and len(b) != 1:
            raise ValueError(f"Population district not mapped: {name}")
        result.append({
            "unit_type": source["unit_type"], "source_unit_name": name,
            "boundary_unit_id": "" if is_total else b.iloc[0].objectid,
            "boundary_district": "Kerala" if is_total else boundary_name,
            "year": "2024", "population_000": numbers[0],
            "population_persons": str(int(numbers[0]) * 1000),
            "malaria_cases": numbers[27], "source_id": "ncvbdc_malaria_2024",
            "source_file": NC_PDF, "source_pdf_page_index": "5",
            "source_sha256": sha256(ROOT / NC_PDF), "check": "PASS", "notes": RATE_NOTE,
        })
        evidence.append(line)
    if len(result) != 15:
        raise ValueError("NCVBDC PDF must contain 14 districts and one total")
    units = [r for r in result if r["unit_type"] == "district"]
    totals = [r for r in result if r["unit_type"] == "state_total"]
    if (len(units) != 14 or len(totals) != 1 or
            {r["boundary_unit_id"] for r in units} != set(boundary.objectid)):
        raise ValueError("Population join is not one to one in both directions")
    for field in ["population_persons", "population_000", "malaria_cases"]:
        if sum(int(r[field]) for r in units) != int(totals[0][field]):
            raise ValueError(f"NCVBDC same-source total failed: {field}")
    return result, evidence, text


def build_data():
    if sha256(ROOT / PDF) != PDF_HASH:
        raise ValueError("Kerala source PDF SHA-256 does not match the retained source")
    info = subprocess.check_output(["pdfinfo", str(ROOT / PDF)], text=True)
    if not re.search(r"^Pages:\s+18\s*$", info, re.M):
        raise ValueError("Kerala source PDF must have 18 pages")
    pages = {p: page_text(ROOT / PDF, p) for p in range(1, 19)}
    printed_pages = {}
    for page, text in pages.items():
        found = re.findall(r"Draft #4.*? - Page (\d+)", text)
        if found != [str(page)]:
            raise ValueError(f"Unclear printed page number on PDF page index {page}: {found}")
        printed_pages[page] = found[0]
    if "January - December 2024" not in pages[2]:
        raise ValueError("DHS annual reporting period changed")
    boundary = load_boundary()
    draft = read_csv(ROOT / DRAFT)
    if (len(draft) != 14 or len({r["source_district"] for r in draft}) != 14 or
            {r["source_district"] for r in draft} != {d[0] for d in DISTRICTS}):
        raise ValueError("Draft must contain the 14 expected district names exactly once")
    parsed = {}
    page_checks = []
    for page in range(1, 19):
        source_name = "Kerala" if page == 2 else dict((p + 3, d[0]) for p, d in enumerate(DISTRICTS)).get(page, "")
        role = "approval" if page == 1 else "annual_state_total" if page == 2 else "annual_district" if page <= 16 else "monthly_state_table"
        if 2 <= page <= 16:
            if page > 2 and source_name not in [line.strip() for line in pages[page].splitlines()]:
                raise ValueError(f"District heading changed on page {page}: {source_name}")
            for key, _, _, label in CATEGORIES:
                parsed[page, key] = category_row(pages[page], label)
        page_checks.append({"pdf_page_index": str(page), "printed_page": printed_pages[page],
                            "role": role, "source_unit_name": source_name,
                            "draft_cells_checked": "6" if 3 <= page <= 16 else "0",
                            "probable_cells_added": "2" if 3 <= page <= 16 else "0",
                            "page_text_sha256": hashlib.sha256(pages[page].encode()).hexdigest(),
                            "check": "PASS", "notes": ""})
    wide, observations, comparison, crosswalk, differences = [], [], [], [], []
    population, nc_evidence, nc_text = checked_population(boundary)
    pop_by_id = {r["boundary_unit_id"]: r for r in population if r["unit_type"] == "district"}
    for page, (name, target, evidence) in enumerate(DISTRICTS, 3):
        b = boundary[boundary.distname == target]
        if len(b) != 1:
            raise ValueError(f"District join failed: {name} -> {target}")
        bid = b.iloc[0].objectid
        crosswalk.append({"source_id": SOURCE_ID, "source_district": name,
                          "source_pdf_page": str(page), "boundary_unit_id": bid,
                          "boundary_district": target, "rule": "rename" if name != target.upper() else "case_only",
                          "evidence": evidence})
        row = {"source_district": name, "year": "2024"}
        for key, _, _, _ in CATEGORIES:
            for measure in ["cases", "deaths"]:
                row[f"{key}_{measure}"] = str(parsed[page, key][measure])
        row.update(source_pdf_page=str(page), source_printed_page=printed_pages[page],
                   source_sha256=PDF_HASH, boundary_unit_id=bid, boundary_district=target,
                   malaria_source_note=MALARIA_NOTE)
        old = next(r for r in draft if r["source_district"] == name)
        for field, value in old.items():
            if field in ["source_district", "year", "source_pdf_page"]:
                if row[field] != value:
                    raise ValueError(f"Draft locator differs: {name}/{field}")
                continue
            if field not in row:
                raise ValueError(f"Unknown draft column: {field}")
            key, measure = field.rsplit("_", 1)
            comparison.append({"source_district": name, "field": field, "draft_value": value,
                               "pdf_value": row[field], "pdf_page_index": str(page),
                               "printed_page": printed_pages[page], "check": "PASS" if row[field] == value else "FAIL",
                               "source_line": parsed[page, key]["source_line"]})
        wide.append(row)
        dhs_cases = int(row["malaria_cases"])
        nc = pop_by_id[bid]
        differences.append({"unit_type": "district", "source_district": name, "boundary_district": target,
                            "dhs_table": "annual_district", "dhs_cases": str(dhs_cases),
                            "ncvbdc_cases": nc["malaria_cases"],
                            "dhs_minus_ncvbdc": str(dhs_cases - int(nc["malaria_cases"])),
                            "dhs_pdf_page": str(page), "ncvbdc_pdf_page": "5", "notes": MALARIA_NOTE})
    if len({r["boundary_unit_id"] for r in crosswalk}) != 14:
        raise ValueError("Kerala join is not one to one")
    join = obs.check_join([r["source_district"] for r in crosswalk], set(boundary.objectid),
                          {r["source_district"]: r["boundary_unit_id"] for r in crosswalk})
    if any(join):
        raise ValueError(f"Two-way district join failed: {join}")
    if len(comparison) != 84 or any(r["check"] != "PASS" for r in comparison):
        raise ValueError("Draft/PDF check failed; retain both values and investigate")
    for page in range(2, 17):
        name = "Kerala" if page == 2 else DISTRICTS[page - 3][0]
        bid = "" if page == 2 else next(r["boundary_unit_id"] for r in crosswalk if r["source_district"] == name)
        for key, disease, definition, _ in CATEGORIES:
            value = parsed[page, key]
            row = dict.fromkeys(obs.FIELDS, "")
            row.update(state="Kerala", source_unit_id="",  # DHS prints no district id.
                       source_unit_name=name, unit_type="state_total" if page == 2 else "district",
                       disease=disease, period_start="2024-01-01", period_end="2024-12-31",
                       case_definition=definition, cases=str(value["cases"]), total_cases=str(value["cases"]),
                       deaths=str(value["deaths"]), observation_status="reported", source_id=SOURCE_ID,
                       source_page=printed_pages[page], boundary_unit_id=bid,
                       mapping_status="state_total_not_mapped" if page == 2 else "mapped_1_to_1",
                       source_file=PDF, source_row=value["source_row"],
                       notes=f"Printed page verified with one-page extraction; PDF page index {page}; sha256 {PDF_HASH}. "
                             "District id, population, tests, and origin split are not reported in this DHS table. "
                             + (MALARIA_NOTE if disease == "malaria" else
                                "Probable dengue is separate; maps use confirmed dengue only." if disease == "dengue" else
                                "Monthly table header is Con:CG; the district row says Chikungunya. No test method is stated."))
            observations.append(row)
    errors = obs.check_duplicate_keys(observations) + obs.check_missing_vs_zero(observations) + obs.check_components(observations)
    total_errors, groups = obs.check_state_totals(observations)
    errors += total_errors
    for key, _, _, _ in CATEGORIES:
        for measure in ["cases", "deaths"]:
            if sum(parsed[p, key][measure] for p in range(3, 17)) != parsed[2, key][measure]:
                errors.append(f"DHS district sum differs from annual state total: {key}/{measure}")
    if errors or groups != 4:
        raise ValueError(f"DHS observation checks failed: {errors}; groups={groups}")
    # Page 17 is a different table. Preserve its printed malaria discrepancy;
    # do not insert a second state-total row in the annual observations.
    monthly_line = next(line for line in pages[17].splitlines() if line.strip().startswith("Total"))
    monthly = re.findall(r"\d+", monthly_line)
    if len(monthly) != 16 or "Malaria" not in pages[17] or "Con:CG" not in pages[17]:
        raise ValueError("Monthly table layout changed")
    monthly_positions = {"chikungunya": 0, "dengue_probable": 2, "dengue_confirmed": 4, "malaria": 10}
    for key, position in monthly_positions.items():
        match = (int(monthly[position]) == parsed[2, key]["cases"] and
                 int(monthly[position + 1]) == parsed[2, key]["deaths"])
        if not match and key != "malaria":
            raise ValueError(f"Unexpected monthly/annual difference: {key}")
    if (parsed[2, "malaria"]["cases"], int(monthly[10]), int(population[-1]["malaria_cases"])) != (952, 948, 954):
        raise ValueError("Known malaria source difference changed; review sources")
    page_checks[16]["notes"] = MALARIA_NOTE
    page_checks[16]["check"] = "REVIEWED_SOURCE_DIFFERENCE"
    page_checks[17]["notes"] = "Monthly tables for other diseases; no additional district counts for the three target diseases."
    nc_total = next(r for r in population if r["unit_type"] == "state_total")
    for role, dhs, page in [("annual_state", parsed[2, "malaria"]["cases"], 2), ("monthly_state", int(monthly[10]), 17)]:
        differences.append({"unit_type": "state_total", "source_district": "Kerala", "boundary_district": "Kerala",
                            "dhs_table": role, "dhs_cases": str(dhs), "ncvbdc_cases": nc_total["malaria_cases"],
                            "dhs_minus_ncvbdc": str(dhs - int(nc_total["malaria_cases"])),
                            "dhs_pdf_page": str(page), "ncvbdc_pdf_page": "5", "notes": MALARIA_NOTE})
    evidence = ["# Kerala 2024 source evidence", "", f"DHS source: `{PDF}`.",
                f"SHA-256: `{PDF_HASH}`. Saved 7 November 2026 (user record).", "",
                "Each DHS printed page was read alone with `pdftotext -layout -f N -l N`. "
                "Its approval stamp prints `Page N`. PDF index and printed page agree on all 18 pages.",
                "Source lines below retain their pdftotext spaces. No count is corrected or moved.", ""]
    for page in range(2, 17):
        name = "Kerala annual state total" if page == 2 else DISTRICTS[page - 3][0]
        evidence += [f"## DHS PDF index {page}; printed page {page}: {name}", "", "```text"]
        evidence += [parsed[page, key]["source_line"] for key, _, _, _ in CATEGORIES]
        evidence += ["```", ""]
    evidence += ["## DHS PDF index 17; printed page 17: monthly state table", "", MALARIA_NOTE, "", "```text"]
    evidence += [line for line in pages[17].splitlines() if any(word in line for word in ["Con:CG", "Dengue", "C         D"])]
    evidence += [monthly_line, "```", "", "## NCVBDC PDF page index 5: population and malaria", "",
                 f"Source: `{NC_PDF}`; SHA-256 `{sha256(ROOT / NC_PDF)}`.",
                 "The source page has no printed page number. The locator is the PDF index. "
                 "Header POP. IN (000'S) means thousands of persons. Each printed value "
                 "matches the checked S02 observation table. The denominator stays separate from the DHS rows.",
                 "", "```text"]
    evidence += [line for line in nc_text.splitlines() if "POP. IN" in line or "(000'S)" in line or "SN " in line]
    evidence += nc_evidence + ["```", ""]
    input_paths = [PDF, DRAFT, NC_PDF, NC_TABLE, "data/observations/crosswalk/crosswalk.csv"]
    input_paths += [str(p.relative_to(ROOT)) for p in sorted((ROOT / BOUNDARY).parent.glob("output.*")) if p.is_file()]
    manifest = {
        "slices": ["KER-DATA", "KER-MAP"], "year": 2024, "source_id": SOURCE_ID,
        "source_file": PDF, "source_sha256": PDF_HASH, "pages": 18,
        "source_saved_date": "2026-11-07 (user record)",
        "inputs_sha256": {p: sha256(ROOT / p) for p in input_paths},
        "draft_check": {"districts": 14, "cells": 84, "differences": 0},
        "probable_dengue": "Parsed separately. Excluded from maps; never added to confirmed.",
        "same_source_totals": {key: {m: parsed[2, key][m] for m in ["cases", "deaths"]} for key, _, _, _ in CATEGORIES},
        "malaria_source_difference": {"dhs_annual": 952, "ncvbdc_annual": 954, "dhs_monthly": 948,
                                      "status": "unresolved", "action": "Preserve all sources; map malaria from existing MAL-MAP only."},
        "population_decision": {"status": "checked_same_year", "source_id": "ncvbdc_malaria_2024",
                                "source_file": NC_PDF, "source_pdf_page_index": 5,
                                "source_unit": "thousand persons", "mapped_unit": "persons",
                                "districts": 14, "population_persons": int(nc_total["population_persons"]),
                                "rate_scale": 100000, "notes": RATE_NOTE},
        "boundary": {"file": BOUNDARY, "crs": "EPSG:4326", "districts": 14,
                     "key": "objectid", "vintage": "Mixed local boundary vintage; Kerala matches 14 districts 1:1. Census 2011 population attributes are not used."},
    }
    outputs = {
        "district_counts_2024.csv": csv_bytes(wide),
        "observations_2024.csv": csv_bytes(observations, obs.FIELDS + ["deaths"]),
        "draft_comparison_2024.csv": csv_bytes(comparison),
        "crosswalk_2024.csv": csv_bytes(crosswalk),
        "population_2024.csv": csv_bytes(population),
        "page_checks_2024.csv": csv_bytes(page_checks),
        "malaria_source_comparison_2024.csv": csv_bytes(differences),
        "source_evidence_2024.md": ("\n".join(evidence)).encode(),
        "manifest_2024.json": (json.dumps(manifest, indent=2, ensure_ascii=False) + "\n").encode(),
    }
    return outputs


def save_or_check(outputs, out_dir, check=False):
    """Never replace different existing output bytes. A fresh folder is required."""
    out_dir = Path(out_dir)
    for name, content in outputs.items():
        path = out_dir / name
        if path.exists():
            if path.read_bytes() != content:
                raise ValueError(f"Saved output differs: {path}; preserve it and choose a fresh --output-dir")
        elif check:
            raise ValueError(f"Missing output: {path}")
    if not check:
        out_dir.mkdir(parents=True, exist_ok=True)
        for name, content in outputs.items():
            path = out_dir / name
            if not path.exists():
                path.write_bytes(content)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=OUT)
    parser.add_argument("--check", action="store_true", help="Compare all saved data with a fresh PDF extraction; write nothing")
    args = parser.parse_args()
    try:
        outputs = build_data()
        save_or_check(outputs, args.output_dir, args.check)
    except (ValueError, OSError, subprocess.CalledProcessError) as error:
        print(f"FAIL: {error}", file=sys.stderr)
        return 1
    print("PASS: source hash; 18 separate pages; 84 draft cells; 28 probable cells; "
          "60 S02 rows; 8 case/death totals; 14 district/population joins")
    print("SOURCE_DIFFERENCE retained: DHS annual 952; NCVBDC 954; DHS monthly 948. See source_evidence_2024.md.")
    print(f"{'Checked' if args.check else 'Wrote'} {len(outputs)} files in {args.output_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
