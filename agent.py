"""Step 4: draft answers to a customer security questionnaire from Velmora's knowledge base.

For each question the agent:
  1. retrieves the closest controls from the ISMS RAG platform (collection built by ingest_kb.py);
  2. decides the answer from the control's status (Implemented -> Yes,
     In progress -> Partially, Missing -> Not yet);
  3. drafts the answer from the recorded evidence only, citing control, owner and review date;
  4. flags for human review: anything not fully implemented, weak matches, and close calls.

No language model writes the answers: every sentence comes from recorded evidence,
so the agent cannot invent a control Velmora does not have.

Usage:  py agent.py <path/to/isms-rag-platform> [questionnaire.csv]
Output: answers.csv/.md (customer_answers.* and heldout_answers.* for the scored sets)
"""
import csv
import re
import os
import sys
from pathlib import Path

HERE = Path(__file__).parent
COLLECTION = "velmora_kb"
# Embedding model: set KB_MODEL to compare models; each model gets its own database.
MODEL = os.environ.get("KB_MODEL", "BAAI/bge-base-en-v1.5")
DB_DIR = Path(__file__).parent / "chroma_db" / MODEL.replace("/", "__")
MIN_SCORE = 0.35      # below this, the best match is too weak to trust
CLOSE_CALL = 0.02     # top two matches this close, with different statuses -> ask a human

VERDICT = {"Implemented": "Yes", "In progress": "Partially", "Missing": "Not yet"}

# Questions that ask for a time, frequency or amount need a number in the evidence.
ASKS_FOR_NUMBER = re.compile(r"\b(how often|how long|how quickly|how fast|how many|within what time|for how long)\b", re.I)
HAS_NUMBER = re.compile(r"\d|\b(daily|weekly|monthly|quarterly|yearly|annual|every)\b", re.I)


def parse(doc_text):
    """kb document 'Key: value' lines -> dict."""
    fields = {}
    for line in doc_text.strip().splitlines():
        key, _, value = line.partition(": ")
        fields[key] = value
    return fields


def draft(question, results):
    best = parse(results[0].content)
    score = results[0].score
    status = best.get("Status", "")
    control = best.get("Control", "").replace("ISO/IEC 27001:2022 ", "")
    flags = []

    if score < MIN_SCORE:
        flags.append(f"weak match ({score:.2f}): check the control is right")
    if status != "Implemented":
        flags.append(f"control is {status.lower()}: confirm wording with the owner")
    if ASKS_FOR_NUMBER.search(question) and not HAS_NUMBER.search(best.get("Evidence", "")):
        flags.append("question asks for a time or frequency; the evidence gives none")
    if len(results) > 1:
        runner_up = parse(results[1].content)
        if (score - results[1].score < CLOSE_CALL
                and runner_up.get("Status") != status):
            flags.append(f"close call with {runner_up.get('Control', '').replace('ISO/IEC 27001:2022 ', '')}")

    verdict = VERDICT.get(status, "Unknown")
    answer = (f"{verdict}. {best.get('Evidence', '')}. "
              f"Control: {control}. Owner: {best.get('Owner', '')}; "
              f"last reviewed {best.get('Last reviewed', 'never')}.")
    return {
        "verdict": verdict,
        "answer": answer,
        "control": control,
        "also_answers": best.get("Also answers", ""),
        "score": f"{score:.2f}",
        "needs_review": "yes" if flags else "no",
        "review_reason": "; ".join(flags),
    }


def main(platform_dir, questionnaire):
    sys.path.insert(0, str(platform_dir))
    from src.vector_store import VectorStore, RAGRetriever

    if not DB_DIR.exists():
        sys.exit("No knowledge base yet: run ingest_kb.py first.")
    retriever = RAGRetriever(VectorStore(collection_name=COLLECTION,
                                         persist_directory=str(DB_DIR),
                                         embedding_model=MODEL))

    with open(questionnaire, newline="", encoding="utf-8") as f:
        questions = list(csv.DictReader(f))

    rows = []
    for q in questions:
        results = retriever.retrieve(q["question"], k=2, min_score=0.0)
        rows.append({"id": q["id"], "question": q["question"], **draft(q["question"], results)})

    # Optional scoring: questionnaires with an expected_control column ("A.5.24|A.5.26")
    if questions and "expected_control" in questions[0]:
        right = wrong_unflagged = 0
        for q, r in zip(questions, rows):
            ok = r["control"].split(" ")[0] in q["expected_control"].split("|")
            right += ok
            wrong_unflagged += (not ok and r["needs_review"] == "no")
        print(f"Score: {right}/{len(rows)} correct controls; "
              f"{wrong_unflagged} wrong answers not flagged for review.")

    out_name = Path(questionnaire).stem.replace("questionnaire", "answers")
    if out_name == Path(questionnaire).stem:
        out_name = "answers"
    with open(HERE / f"{out_name}.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)

    flagged = [r for r in rows if r["needs_review"] == "yes"]
    lines = [
        "# Velmora Payments: draft answers (fictional company)",
        "",
        f"{len(rows)} questions answered from the knowledge base; "
        f"{len(rows) - len(flagged)} ready to send, {len(flagged)} flagged for human review.",
        "",
        "| ID | Question | Draft answer | Control | Review |",
        "|---|---|---|---|---|",
    ]
    for r in rows:
        review = r["review_reason"] if r["needs_review"] == "yes" else "ready"
        lines.append(f"| {r['id']} | {r['question']} | {r['answer']} | {r['control']} | {review} |")
    (HERE / f"{out_name}.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    print(f"{len(rows)} answers drafted: {len(rows) - len(flagged)} ready, "
          f"{len(flagged)} flagged for review. See {out_name}.md")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    main(Path(sys.argv[1]),
         Path(sys.argv[2]) if len(sys.argv) > 2 else HERE / "customer_questionnaire.csv")
