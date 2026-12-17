"""Step 3a: turn controls.csv into knowledge-base documents for the ISMS RAG platform.

One text file per Annex A control, written so a retriever can match it to a
customer question: the control, Velmora's status and evidence, who owns it, when
it was last reviewed, and which NIS2, DORA and SOC 2 requirements it answers.

Usage:  py build_kb.py
Output: kb/<control>.txt  (fictional company data, safe to publish)
"""
import csv
import re
from pathlib import Path

HERE = Path(__file__).parent
KB = HERE / "kb"


def safe_name(control):
    return re.sub(r"[^A-Za-z0-9.]+", "_", control).strip("_")


def load_titles():
    """Annex A control names, so the retriever knows what A.8.5 is about."""
    with open(HERE / "annex_a_titles.csv", newline="", encoding="utf-8") as f:
        return {r["annex_a_control"]: r["title"] for r in csv.DictReader(f)}


def load_topics():
    """Plain customer wording for what each control covers (improves matching)."""
    path = HERE / "customer_topics.csv"
    if not path.exists():
        return {}
    with open(path, newline="", encoding="utf-8") as f:
        return {r["annex_a_control"]: r["customers_ask_about"] for r in csv.DictReader(f)}


def to_text(row, title, topics=""):
    frameworks = [f"{label}: {row[col]}" for label, col in
                  (("NIS2", "nis2"), ("DORA", "dora"), ("SOC 2", "soc2")) if row[col]]
    lines = [
        f"Company: Velmora Payments (fictional)",
        f"Control: ISO/IEC 27001:2022 {row['annex_a_control']} {title}",
        f"Customers ask about: {topics or title}",
        f"Status: {row['status']}",
        f"Evidence: {row['evidence'] or 'none recorded'}",
        f"Owner: {row['owner'] or 'not assigned'}",
        f"Last reviewed: {row['last_reviewed'] or 'never'}",
        "Also answers: " + ("; ".join(frameworks) if frameworks else "ISO 27001 only"),
    ]
    if row["partial_or_gap_requirements"]:
        lines.append("ISO 27001 only partly covers: " + row["partial_or_gap_requirements"])
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    KB.mkdir(exist_ok=True)
    with open(HERE / "controls.csv", newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    titles, topics = load_titles(), load_topics()
    for row in rows:
        ctl = row["annex_a_control"]
        (KB / f"{safe_name(ctl)}.txt").write_text(
            to_text(row, titles.get(ctl, ""), topics.get(ctl, "")), encoding="utf-8")
    print(f"{len(rows)} knowledge-base documents written to {KB.name}/")
