"""
Evaluation framework (Day 3 + Day 4).

Loads a bundled dataset of 40 question / expected-section pairs and runs
each question through the **existing** retrieval + Q&A pipeline. It then
compares the cited (verified) sections against the expected sections and
computes:

  * Citation accuracy   = (valid cited section refs / total cited refs) × 100
  * Expected-section   = (expected sections found / total expected) × 100
    coverage
  * Refusal rate       = (refused answers / processed questions) × 100
  * Processed / failed = questions that ran successfully vs. errored
  * Valid / invalid citation counts

The dataset uses clearly-labelled SYNTHETIC test fixtures. It is NOT real
Indian law and the reported numbers must not be claimed as real legal
citation accuracy. The framework is ready to evaluate actual documents once
they are ingested.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy.orm import Session

from backend.app.qa import answer_question
from backend.app.models import Section

EVAL_DATASET_PATH = Path(__file__).resolve().parent.parent.parent / "data" / "eval_questions.json"


def load_eval_dataset() -> list[dict]:
    """Load the bundled 40-question evaluation dataset."""
    with open(EVAL_DATASET_PATH, "r", encoding="utf-8") as fh:
        return json.load(fh)


def _section_matches(section_number: str, doc_title: str, dataset_entry: dict) -> bool:
    """Check whether a cited section matches an expected section/document."""
    expected_sec = dataset_entry.get("expected_section", "").strip().lower()
    expected_doc = dataset_entry.get("expected_document", "").strip().lower()
    sec_ok = section_number.strip().lower() == expected_sec
    doc_ok = not expected_doc or doc_title.strip().lower() == expected_doc
    return sec_ok and doc_ok


def run_evaluation(db: Session, limit: int = 0) -> dict:
    """Run the full evaluation and return a summary dict."""
    dataset = load_eval_dataset()
    if limit and limit > 0:
        dataset = dataset[:limit]

    results = []
    total_cited = 0
    valid_cited = 0
    missing_expected = 0
    refused_count = 0
    failed_count = 0

    for entry in dataset:
        qid = entry["id"]
        question = entry["question"]
        expected_section = entry.get("expected_section", "")
        expected_document = entry.get("expected_document", "")
        try:
            ans = answer_question(db, question)
            refused = bool(ans.refused)
            cites = []
            try:
                cites = json.loads(ans.citations_json or "[]")
            except Exception:
                cites = []
            if refused:
                refused_count += 1
        except Exception as exc:
            failed_count += 1
            results.append(
                {
                    "id": qid,
                    "question": question,
                    "expected_document": expected_document,
                    "expected_section": expected_section,
                    "expected_found": False,
                    "refused": False,
                    "cited_sections": [],
                    "valid_citations": 0,
                    "invalid_citations": 0,
                    "correct": False,
                    "error": str(exc),
                }
            )
            missing_expected += 1
            continue

        cited_labels = [c.get("citation_label", "") for c in cites]
        cited_section_numbers = [c.get("section_number", "") for c in cites]

        # All citations returned by the pipeline are verified (citation.py
        # guarantees this), so each cited ref counts toward the denominator.
        total_cited += len(cites)

        expected_found = any(
            _section_matches(num, c.get("document_title", ""), entry)
            for num, c in zip(cited_section_numbers, cites)
        ) if cites else False

        # A citation is "valid" if it points to a real, existing section in
        # the DB (re-validated defensively here).
        valid = 0
        for c in cites:
            sec = db.query(Section).filter(Section.id == c.get("section_id")).first()
            if sec:
                valid += 1
        valid_cited += valid

        if not expected_found:
            missing_expected += 1

        results.append(
            {
                "id": qid,
                "question": question,
                "expected_document": expected_document,
                "expected_section": expected_section,
                "expected_found": expected_found,
                "refused": refused,
                "cited_sections": cited_labels,
                "valid_citations": valid,
                "invalid_citations": len(cites) - valid,
                "correct": expected_found,
                "error": None,
            }
        )

    citation_accuracy = (valid_cited / total_cited * 100) if total_cited else 0.0
    processed = len([r for r in results if r["error"] is None])
    total_expected = len(results)
    coverage = ((total_expected - missing_expected) / total_expected * 100) if total_expected else 0.0
    refusal_rate = (refused_count / processed * 100) if processed else 0.0

    return {
        "total_questions": total_expected,
        "processed": processed,
        "failed": failed_count,
        "refused": refused_count,
        "refusal_rate": round(refusal_rate, 2),
        "valid_citations": valid_cited,
        "invalid_citations": total_cited - valid_cited,
        "missing_expected": missing_expected,
        "citation_accuracy": round(citation_accuracy, 2),
        "expected_section_coverage": round(coverage, 2),
        "results": results,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "metrics_explanation": {
            "citation_accuracy": "(valid cited section references / total cited section references) x 100. Measures whether every citation points to a real section in the corpus.",
            "expected_section_coverage": "(expected sections found in citations / total questions) x 100. Measures whether the right provision was retrieved, independently of citation validity.",
            "refusal_rate": "(refused answers / processed questions) x 100. Measures how often the system declined to answer for lack of supporting evidence.",
            "processed": "Questions that ran through the pipeline without an internal error.",
            "failed": "Questions that raised an error during processing.",
        },
        "is_synthetic_fixture": True,
        "disclaimer": (
            "This dataset uses clearly-labelled synthetic test fixtures, not real "
            "Indian law. Results demonstrate the evaluation framework and must not "
            "be claimed as real legal citation accuracy."
        ),
    }
