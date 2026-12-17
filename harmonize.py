"""Step 1: build one harmonized control set from the NIS2, DORA and SOC 2 mappings.

Reads the three framework-to-ISO 27001 mappings from the sibling project
nis2-dora-iso27001-mapping and turns them around: one row per ISO/IEC 27001:2022
Annex A control, listing every NIS2, DORA and SOC 2 requirement it helps satisfy.
That is the "gather once, comply many" list: evidence collected for one control
can be reused for every framework on its row.

Usage:  py harmonize.py [path/to/mapping/folder]
Output: controls.csv
"""
import csv
import sys
from collections import defaultdict
from pathlib import Path

DEFAULT_MAPPING = Path(__file__).parent.parent / "nis2-dora-iso27001-mapping" / "mapping"

# file name -> (framework label, column holding the requirement id)
SOURCES = {
    "nis2_to_iso27001.csv": ("NIS2", "nis2_ref"),
    "dora_to_iso27001.csv": ("DORA", "dora_ref"),
    "soc2_to_iso27001.csv": ("SOC 2", "tsc_ref"),
}


def split_refs(cell):
    """'A.5.1; A.5.2' -> ['A.5.1', 'A.5.2']; '-' or '' -> []"""
    return [r.strip() for r in (cell or "").split(";") if r.strip() and r.strip() != "-"]


def control_sort_key(ref):
    """Sort A.5.2 before A.5.10."""
    return [(0, int(p)) if p.isdigit() else (1, p) for p in ref.replace("A.", "").split(".")]


def harmonize(mapping_dir):
    controls = defaultdict(lambda: {"NIS2": [], "DORA": [], "SOC 2": [], "gaps": []})
    for file_name, (framework, ref_col) in SOURCES.items():
        with open(mapping_dir / file_name, newline="", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                req = row[ref_col]
                for control in split_refs(row["iso27001_annex_a"]):
                    controls[control][framework].append(req)
                    if row["coverage"] != "Full":
                        controls[control]["gaps"].append(f"{framework} {req}")
    return controls


FRAMEWORKS = ("NIS2", "DORA", "SOC 2")


def load_evidence(path):
    """Step 2: Velmora's evidence per control (status, evidence, owner, last review)."""
    if not path.exists():
        return {}
    with open(path, newline="", encoding="utf-8") as f:
        return {row["annex_a_control"]: row for row in csv.DictReader(f)}


def write_csv(controls, evidence, out_path):
    with open(out_path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["annex_a_control", "nis2", "dora", "soc2", "frameworks_covered",
                    "partial_or_gap_requirements", "status", "evidence", "owner", "last_reviewed"])
        for control in sorted(controls, key=control_sort_key):
            c = controls[control]
            covered = sum(1 for fw in FRAMEWORKS if c[fw])
            e = evidence.get(control, {})
            w.writerow([control, "; ".join(c["NIS2"]), "; ".join(c["DORA"]), "; ".join(c["SOC 2"]),
                        covered, "; ".join(c["gaps"]), e.get("status", "No evidence yet"),
                        e.get("evidence", ""), e.get("owner", ""), e.get("last_reviewed", "")])


def readiness(controls, evidence):
    """Per framework: share of its mapped controls that are Implemented."""
    lines = []
    for fw in FRAMEWORKS:
        mapped = [ctl for ctl, c in controls.items() if c[fw]]
        done = [ctl for ctl in mapped if evidence.get(ctl, {}).get("status") == "Implemented"]
        lines.append(f"  {fw}: {len(done)}/{len(mapped)} mapped controls implemented "
                     f"({100 * len(done) // len(mapped)}%)")
    return "\n".join(lines)


if __name__ == "__main__":
    here = Path(__file__).parent
    mapping_dir = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_MAPPING
    controls = harmonize(mapping_dir)
    evidence = load_evidence(here / "evidence.csv")
    out = here / "controls.csv"
    write_csv(controls, evidence, out)
    multi = sum(1 for c in controls.values() if sum(1 for fw in FRAMEWORKS if c[fw]) > 1)
    print(f"{len(controls)} Annex A controls written to {out.name}; "
          f"{multi} of them serve more than one framework.")
    if evidence:
        open_items = [ctl for ctl, e in evidence.items() if e["status"] != "Implemented"]
        print(f"Evidence for {len(evidence)} controls; not yet implemented: {', '.join(open_items)}")
        print("Readiness (controls with evidence marked Implemented):")
        print(readiness(controls, evidence))
