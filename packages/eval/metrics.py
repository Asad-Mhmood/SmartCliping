"""
Evaluation metrics for the Clip Strategist pipeline.

Metrics (from design doc §16):
  - standalone_approval_rate  : % of selected clips labeled "standalone" by a human
  - top5_precision            : % of top-5 clips that are usable (standalone or close)
  - context_dependency_rate   : % of selected clips labeled "context_dependent"
  - duplicate_topic_rate      : % of selected clips covering a repeated topic
"""

from __future__ import annotations

from typing import List, Dict, Any


def compute_metrics(evaluations: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    evaluations: list of dicts with keys:
        candidate_id, human_label, final_score, topic_ids, rank (1-based)
    """
    if not evaluations:
        return {
            "total": 0,
            "standalone_approval_rate": None,
            "top5_precision": None,
            "context_dependency_rate": None,
            "duplicate_topic_rate": None,
        }

    total = len(evaluations)
    standalone = sum(1 for e in evaluations if e["human_label"] == "standalone")
    context_dep = sum(1 for e in evaluations if e["human_label"] == "context_dependent")

    # Top-5 precision: % of top-5 ranked clips that are usable (standalone or weak, not context_dependent)
    top5 = sorted(evaluations, key=lambda e: e.get("rank", 999))[:5]
    top5_usable = sum(1 for e in top5 if e["human_label"] != "context_dependent")
    top5_precision = top5_usable / len(top5) if top5 else None

    # Duplicate topic rate: clips sharing a topic with another selected clip
    all_topic_ids: list = []
    duplicates = 0
    for e in evaluations:
        topics = e.get("topic_ids", [])
        for t in topics:
            if t in all_topic_ids:
                duplicates += 1
                break
        all_topic_ids.extend(topics)

    return {
        "total": total,
        "standalone_approval_rate": round(standalone / total, 4),
        "top5_precision": round(top5_precision, 4) if top5_precision is not None else None,
        "context_dependency_rate": round(context_dep / total, 4),
        "duplicate_topic_rate": round(duplicates / total, 4),
    }


def compare_with_baseline(
    agent_evals: List[Dict[str, Any]],
    baseline_evals: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """
    Compare agent metrics against a fixed-window baseline.
    Returns a comparison dict for the README evaluation table.
    """
    agent = compute_metrics(agent_evals)
    baseline = compute_metrics(baseline_evals)

    def _delta(key: str) -> str:
        a, b = agent.get(key), baseline.get(key)
        if a is None or b is None:
            return "n/a"
        diff = a - b
        sign = "+" if diff >= 0 else ""
        return f"{sign}{diff:.1%}"

    return {
        "agent": agent,
        "baseline": baseline,
        "delta": {
            "standalone_approval_rate": _delta("standalone_approval_rate"),
            "top5_precision": _delta("top5_precision"),
            "context_dependency_rate": _delta("context_dependency_rate"),
            "duplicate_topic_rate": _delta("duplicate_topic_rate"),
        },
    }
