"""
run_eval.py
-----------
CLI evaluation script. Run after labelling candidates via the UI.

Usage:
    python run_eval.py --video_id <id>
    python run_eval.py --all
    python run_eval.py --all --baseline  (uses fixed 60s windows as baseline)

Output: prints a Markdown table to stdout and writes eval_report.json.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

# Make packages importable
_root = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(_root / "apps" / "api"))
sys.path.insert(0, str(_root / "packages" / "schemas"))

from database import CandidateRow, EvaluationRow, ScoreRow, SessionLocal
from metrics import compute_metrics, compare_with_baseline


def load_evals(video_id: str | None = None) -> list:
    db = SessionLocal()
    try:
        query = db.query(EvaluationRow, CandidateRow, ScoreRow).join(
            CandidateRow, EvaluationRow.candidate_id == CandidateRow.id
        ).outerjoin(
            ScoreRow, ScoreRow.candidate_id == CandidateRow.id
        )
        if video_id:
            query = query.filter(CandidateRow.video_id == video_id)

        rows = query.all()
        result = []
        for i, (ev, cand, score) in enumerate(rows):
            result.append({
                "candidate_id": ev.candidate_id,
                "human_label": ev.human_label,
                "final_score": score.final_score if score else 0.0,
                "topic_ids": json.loads(cand.topic_ids_json),
                "rank": i + 1,
            })
        return result
    finally:
        db.close()


def print_table(metrics: dict) -> None:
    print("\n## Evaluation Results\n")
    print(f"| Metric                    | Value   |")
    print(f"|---------------------------|---------|")
    for k, v in metrics.items():
        if k == "total":
            print(f"| Total labelled clips      | {v}    |")
        elif v is None:
            print(f"| {k:<25} | n/a     |")
        else:
            print(f"| {k:<25} | {v:.1%}  |")
    print()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--video_id", default=None)
    parser.add_argument("--all", action="store_true")
    parser.add_argument("--baseline", action="store_true")
    args = parser.parse_args()

    video_id = None if args.all else args.video_id
    evals = load_evals(video_id)

    if not evals:
        print("No evaluations found. Label candidates via the UI first.")
        sys.exit(0)

    metrics = compute_metrics(evals)

    if args.baseline:
        # Baseline: fixed 60s windows (no agent scoring)
        baseline_evals = [
            {**e, "final_score": 5.0, "topic_ids": [], "rank": e["rank"]}
            for e in evals
        ]
        comparison = compare_with_baseline(evals, baseline_evals)
        print("\n### Agent vs Baseline\n")
        print(f"| Metric                    | Agent   | Baseline | Delta   |")
        print(f"|---------------------------|---------|----------|---------|")
        for k in ["standalone_approval_rate", "top5_precision", "context_dependency_rate", "duplicate_topic_rate"]:
            a = comparison["agent"].get(k)
            b = comparison["baseline"].get(k)
            d = comparison["delta"].get(k, "n/a")
            a_str = f"{a:.1%}" if a is not None else "n/a"
            b_str = f"{b:.1%}" if b is not None else "n/a"
            print(f"| {k:<25} | {a_str:<7} | {b_str:<8} | {d:<7} |")
        print()
        report = comparison
    else:
        print_table(metrics)
        report = {"metrics": metrics}

    out = Path("eval_report.json")
    out.write_text(json.dumps(report, indent=2))
    print(f"Report saved to {out}")


if __name__ == "__main__":
    main()
