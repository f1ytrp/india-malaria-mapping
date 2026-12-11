"""MAL-2025: parse the retained NCVBDC PDF, one page at a time.

The checked header has 36 numeric cells after District. Require every cell.
Stop on a changed layout or a missing cell; never shift a value or fill a zero.
The source population stays in persons. API conversion belongs to the builder.

Run: /usr/bin/python -I scripts/observations/parse_ncvbdc_malaria_2025.py
"""
import hashlib
import re
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import observations as obs  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
SOURCE = "data/disease-reports/ncvbdc-malaria-2025.pdf"
SHA256 = "8e322071213338eaad7033c772a807fda757d934dfb381d2ad6a2459c4ca3b10"
URL = "https://ncvbdc.mohfw.gov.in/WriteReadData/l892s/87226817751785920429.pdf"
OUT = ROOT / "data/observations/malaria_ncvbdc_2025.csv"
NOTES = ROOT / "data/observations/malaria_ncvbdc_2025_notes.md"
STATES = ("Jharkhand", "Karnataka", "Kerala", "Madhya Pradesh", "Maharashtra",
          "Chhattisgarh", "Odisha",  # NEW-OBS (Lane B task B1)
          "Gujarat", "Mizoram", "Tripura")  # NEW-STRETCH (Lane B task B8)
PAGES = (3, 4, 5, 6, 7, 8, 9, 10, 11)  # 3-4 Chhattisgarh, 4-5 Gujarat, 8 Mizoram, 8-9 Odisha, 11 Tripura (NEW-OBS, NEW-STRETCH)
PAGE_NOTE = "PDF page index; report prints no page numbers"
OVERLAP_UNITS = {"Pune", "Pune Mc#", "Nagpur", "Nagpur Mc#", "Thane", "Thane Mc#"}
OVERLAP_FLAG = ("denominator: district row only; Mc# population overlaps "
                "(2023 district + MC sums match 2025 district rows)")
# NEW-OBS: pdftotext prints one space between these long unit names and Population.
# Split only at the exact name; all 36 cells are still required.
GLUED_NAMES = ("Manendragarh-Chirmiri-Bharatpur(M C B)",)
GLUED_NOTE = ("pdftotext prints one space between unit name and Population; "
              "split at the exact unit name (user decision 20 Nov 2026, NEW-OBS)")
ROW = re.compile(r"^\s*(?:(\d+)\s+)?(" + "|".join(STATES) + r")\s{2,}(.*?)\s{2,}(\d.*)$")
LEAVES = (["Slides", "RDT", "Others"] * 2 + ["Collected"] +
          ["Pv", "Pf", "Mix", "Pm", "Po", "Total"] * 3 + ["nt", "Done"])
# Offsets in the checked numeric cells. The three case groups have six cells each.
COLUMNS = {"population": 0, "slides_tested": 4, "rdt_tested": 5,
           "others_tested": 6, "total_tested": 8, "indigenous_cases": 14,
           "imported_cases": 20, "total_cases": 26}


def page_text(page):
    return subprocess.check_output(
        ["pdftotext", "-layout", "-f", str(page), "-l", str(page), str(ROOT / SOURCE), "-"],
        text=True)


def parse_page(text, page):
    lines = text.splitlines()
    if (len(lines) < 3 or lines[2].split() != LEAVES or
            re.split(r"\s{2,}", lines[0].strip()) !=
            ["Sample Collected", "Sample Tested", "Total", "Indigenous Cases",
             "Imported Cases", "Total Cases", "Treatme"] or
            lines[1].split() != ["SN", "State", "District", "Population", "Total", "Tested",
                                 "Pf%", "ABER", "API", "TPR", "AFI", "TFR", "PVD", "PFD"]):
        raise ValueError(f"PDF page index {page}: header changed; inspect the page")
    out = []
    for line_number, line in enumerate(lines, 1):
        match = ROW.fullmatch(line)
        if not match:
            if any(re.match(r"^\s*(?:\d+\s+)?" + state + r"\s{2,}", line) for state in STATES):
                raise ValueError(f"PDF page index {page}, line {line_number}: unclear row\n{line}")
            continue
        sn, state, name, tail = match.groups()
        glued = next((g for g in GLUED_NAMES if re.fullmatch(re.escape(g) + r" \d+", name.strip())), None)
        if glued:
            name, tail = glued, name.strip()[len(glued) + 1:] + " " + tail
        values = tail.split()
        if len(values) != 36 or not all(re.fullmatch(r"\d+", v) for v in values[:27] + values[33:]):
            raise ValueError(f"PDF page index {page}, line {line_number}: missing or unclear cell\n{line}")
        vals = {field: int(values[index]) for field, index in COLUMNS.items()}
        total = name == f"Total {state}"
        if total != (sn is None):
            raise ValueError(f"PDF page index {page}: unclear row type\n{line}")
        notes = [PAGE_NOTE, f"table 1, line {line_number}", "API numerator: Total Cases / Total"]
        if glued:
            notes.append(GLUED_NOTE)
        if vals["others_tested"] > 0:
            notes.append(f"Others tested: {vals['others_tested']}; printed Total Tested: {vals['total_tested']}; "
                         "tests_examined excludes Others; printed ABER uses Total Tested (user decision)")
        if "#" in name:
            notes.append("'#' mark: non-civil reporting unit (inferred; no legend in PDF)" if "##" not in name else
                         "'##' mark: meaning unknown (no legend in PDF)")
        if state == "Jharkhand":
            notes.append("Jharkhand reports 0 imported cases in every row; reporting note, not a verified zero")
        if state == "Karnataka" and name == "Bengaluru Urban":
            notes.append("D5: population footprint flagged; API unvalidated (multiple flagged years); see population_check.csv")
        if state == "Maharashtra" and name in OVERLAP_UNITS:
            notes += [OVERLAP_FLAG, "user decision 13 Nov 2026; overlap is a hypothesis; 2025 exception to D5"]
        row = dict(
            state=state, source_unit_id=sn or "", source_unit_name=name.strip(),
            unit_type=obs.TOTAL_TYPE if total else "special_unit" if "#" in name else "district",
            disease="malaria", period_start="2025-01-01", period_end="2025-12-31",
            case_definition="total (indigenous + imported)", cases=vals["total_cases"],
            observation_status="reported", source_id="ncvbdc_malaria_2025", source_page=page,
            boundary_unit_id="", mapping_status="", indigenous_cases=vals["indigenous_cases"],
            imported_cases=vals["imported_cases"], total_cases=vals["total_cases"],
            tests_examined=vals["slides_tested"] + vals["rdt_tested"], population=vals["population"],
            population_unit="persons", source_file=SOURCE, source_sheet="", source_row="",
            notes="; ".join(notes), _line=line)
        out.append(row)
    return out


def check_totals(rows, source_mismatches=None):
    errors = []
    for state in STATES:
        units = [r for r in rows if r["state"] == state and r["unit_type"] != obs.TOTAL_TYPE]
        printed = [r for r in rows if r["state"] == state and r["unit_type"] == obs.TOTAL_TYPE]
        if len(printed) != 1 or not units:
            errors.append(f"{state}: need unit rows and one printed total")
            continue
        fields = ("cases", "indigenous_cases", "imported_cases", "total_cases", "tests_examined", "population")
        sums = {f: None if any(r[f] in (None, "") for r in units) else sum(r[f] for r in units) for f in fields}
        for field in fields:
            status = obs.state_total_status(printed[0], sums, field)
            if status == "PASS":
                continue
            message = f"{state} {field}: units sum {sums[field]} != printed {printed[0][field]}"
            if status == "SOURCE_MISMATCH":
                if source_mismatches is not None:
                    source_mismatches.append(message)
                else:
                    errors.append(message)
            else:
                errors.append(message)
    return errors


def write_notes(rows, pages):
    lines = ["# NCVBDC malaria 2025: source evidence", "",
             f"Source: `{SOURCE}`.", f"Original URL: {URL}", f"SHA-256: `{SHA256}`.", "",
             PAGE_NOTE + ". Each page was extracted separately with `pdftotext -layout -f N -l N`.", "",
             "Population stays in persons. The layer builder converts it to thousands for API.",
             "API numerator = Total Cases / Total. No separate mass-screening case column is printed.",
             "tests_examined = Sample Tested / Slides + RDT. Positive Others tested and printed Total Tested stay in row notes.",
             "The PDF's printed ABER uses Total Tested (user decision, 13 Nov 2026).", "",
             "Maharashtra 2025 exception: aggregate cases for Pune, Nagpur and Thane with their Mc# rows.",
             "Use only the district row population for API. Preserve all printed populations for the source sum check.",
             "The user approved the overlap hypothesis. Thane has no separate Mc# row in 2023.", "",
             "## PDF columns", "",
             "| PDF column | CSV column |", "| --- | --- |",
             "| State; SN; District | state; source_unit_id; source_unit_name |",
             "| Population | population; population_unit = persons |",
             "| Indigenous Cases / Total | indigenous_cases |",
             "| Imported Cases / Total | imported_cases |",
             "| Total Cases / Total | cases; total_cases |",
             "| Sample Tested / Slides + RDT | tests_examined |",
             "| Others tested; printed Total Tested | notes when Others tested is positive |", "",
             "## Same-source sums", "",
             "Compare the unit sums with the printed state rows quoted below. Tests use the approved Slides + RDT definition.",
             "Only the exact approved Karnataka split is SOURCE_MISMATCH. Other differences FAIL. No source value is adjusted.", "",
             "| State | Unit rows | Cases | Indigenous | Imported | Tests | Population, persons | Check |",
             "| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |"]
    for state in STATES:
        units = [r for r in rows if r["state"] == state and r["unit_type"] != obs.TOTAL_TYPE]
        sums = [sum(r[f] for r in units) for f in ("cases", "indigenous_cases", "imported_cases", "tests_examined", "population")]
        printed = next(r for r in rows if r["state"] == state and r["unit_type"] == obs.TOTAL_TYPE)
        values = [str(value) if value == printed[field] else f"{value}; printed {printed[field]}"
                  for value, field in zip(sums, ("cases", "indigenous_cases", "imported_cases", "tests_examined", "population"))]
        mismatches = []
        errors = check_totals(rows, mismatches)
        status = ("FAIL" if any(e.startswith(state + ':') or e.startswith(state + ' ') for e in errors) else
                  "SOURCE_MISMATCH" if any(e.startswith(state + ' ') for e in mismatches) else "PASS")
        lines.append(f"| {state} | {len(units)} | " + " | ".join(values) + f" | {status} |")
    lines += ["", "## Documented source exception", ""]
    mismatches = []
    errors = check_totals(rows, mismatches)
    lines += ["SOURCE_MISMATCH " + message for message in mismatches]
    if mismatches:
        lines += ["", obs.SOURCE_MISMATCH_NOTE,
                  "User decision, 14 November 2026: retain the printed district rows and the printed state row.",
                  "The difference is 4 Pv + 1 Mix. The PDF does not identify the district. No case is moved.",
                  "Total cases still PASS. The atlas accepts only this exact listed exception; any other difference FAILS."]
    lines += errors if errors else ["Unlisted failures: none."]
    if errors:
        lines += ["", "The Karnataka indigenous/imported components do not reconcile with the printed state row.",
                  "Every Karnataka row carries the discrepancy in notes. The PDF page image was also inspected.",
                  "The source does not identify the row or total that needs correction. No correction is inferred.",
                  "An unlisted difference remains FAIL and blocks the atlas."]
    lines += ["", "## Exact pdftotext lines", "",
              "These are the exact source lines for every CSV row. The source page index and table line are also in the CSV.", ""]
    by_page = defaultdict(list)
    for row in rows:
        by_page[row["source_page"]].append(row["_line"])
    for page in PAGES:
        lines += [f"### PDF page index {page}", "",
                  f"Command: `pdftotext -layout -f {page} -l {page} {SOURCE} -`.", "", "```text"]
        lines += pages[page].splitlines()[:3] + by_page[page] + ["```", ""]
    NOTES.write_text("\n".join(lines), encoding="utf-8")


def main():
    actual = hashlib.sha256((ROOT / SOURCE).read_bytes()).hexdigest()
    if actual != SHA256:
        raise ValueError(f"source SHA-256 mismatch: {actual}")
    pages = {page: page_text(page) for page in PAGES}
    rows = [row for page in PAGES for row in parse_page(pages[page], page)]
    mismatches = []
    errors = check_totals(rows, mismatches)
    for row in rows:
        affected = [e for e in errors if e.startswith(row["state"] + ':') or e.startswith(row["state"] + ' ')]
        if affected:
            row["notes"] += "; same-source state component check failed: " + "; ".join(affected)
            row["notes"] += "; source values retained; split unreconciled; blocks atlas"
        if any(m.startswith(row["state"] + ' ') for m in mismatches):
            row["notes"] += "; SOURCE_MISMATCH (user decision 14 Nov 2026): " + obs.SOURCE_MISMATCH_NOTE
            row["notes"] += "; printed district cases retained; no district identified; no case moved"
    obs.write(OUT, rows)
    write_notes(rows, pages)
    print(f"{OUT.relative_to(ROOT)}: {len(rows)} rows; SHA-256 {actual}")
    for state in STATES:
        status = ("FAIL" if any(e.startswith(state + ':') or e.startswith(state + ' ') for e in errors) else
                  "SOURCE_MISMATCH" if any(m.startswith(state + ' ') for m in mismatches) else "PASS")
        print(f"  {status}  {state}: source total checks")
    for message in mismatches:
        print("  SOURCE_MISMATCH", message)
    if mismatches and not errors:
        print("  PASS  total_cases: district sums equal printed state totals")
    for error in errors:
        print("  FAIL", error)
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
