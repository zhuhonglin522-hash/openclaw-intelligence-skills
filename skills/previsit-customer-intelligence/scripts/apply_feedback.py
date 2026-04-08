from __future__ import annotations

import argparse
import json
from copy import deepcopy
from pathlib import Path
from typing import Any

from pci_types import IMPACT_WEIGHTS, PRIORITY_THRESHOLDS, PRIORITY_WEIGHTS, RELEVANCE_WEIGHTS, compact_json, utc_now


MAX_DELTA = 5
MIN_WEIGHT = 5
MAX_WEIGHT = 50


def normalize(weights: dict[str, int]) -> dict[str, int]:
    total = sum(weights.values()) or 1
    scaled = {key: max(MIN_WEIGHT, min(MAX_WEIGHT, int(round(value * 100 / total)))) for key, value in weights.items()}
    remainder = 100 - sum(scaled.values())
    keys = list(scaled.keys())
    index = 0
    while remainder != 0 and keys:
        key = keys[index % len(keys)]
        if remainder > 0 and scaled[key] < MAX_WEIGHT:
            scaled[key] += 1
            remainder -= 1
        elif remainder < 0 and scaled[key] > MIN_WEIGHT:
            scaled[key] -= 1
            remainder += 1
        index += 1
    return scaled


def clamp_adjust(weight: int, delta: int) -> int:
    delta = max(-MAX_DELTA, min(MAX_DELTA, delta))
    return max(MIN_WEIGHT, min(MAX_WEIGHT, weight + delta))


def summarize_feedback(feedback_items: list[dict[str, Any]]) -> dict[str, int]:
    counters = {
        "positive": 0,
        "negative": 0,
        "stale": 0,
        "duplicate": 0,
    }
    for item in feedback_items:
        if item.get("adopted") or item.get("converted_to_opportunity"):
            counters["positive"] += 1
        if item.get("marked_invalid"):
            counters["negative"] += 1
        if item.get("marked_outdated"):
            counters["stale"] += 1
        if item.get("marked_duplicate"):
            counters["duplicate"] += 1
    return counters


def apply_feedback(settings: dict[str, Any], feedback_items: list[dict[str, Any]]) -> dict[str, Any]:
    impact = json.loads(settings.get("impact_weights_json") or compact_json(IMPACT_WEIGHTS))
    relevance = json.loads(settings.get("relevance_weights_json") or compact_json(RELEVANCE_WEIGHTS))
    priority = json.loads(settings.get("priority_weights_json") or compact_json(PRIORITY_WEIGHTS))
    thresholds = json.loads(settings.get("thresholds_json") or compact_json(PRIORITY_THRESHOLDS))

    summary = summarize_feedback(feedback_items)
    updated_impact = deepcopy(impact)
    updated_relevance = deepcopy(relevance)
    updated_priority = deepcopy(priority)

    if summary["positive"] > summary["negative"]:
        updated_priority["actionability"] = clamp_adjust(updated_priority["actionability"], 3)
        updated_relevance["scenario_match"] = clamp_adjust(updated_relevance["scenario_match"], 2)
    if summary["negative"] > 0:
        updated_priority["trust"] = clamp_adjust(updated_priority["trust"], 3)
        updated_impact["credibility"] = clamp_adjust(updated_impact["credibility"], 3)
    if summary["stale"] > 0:
        updated_impact["timeliness"] = clamp_adjust(updated_impact["timeliness"], 4)
        thresholds["P1"] = max(50, min(90, thresholds["P1"] + 2))
    if summary["duplicate"] > 0:
        updated_priority["relevance"] = clamp_adjust(updated_priority["relevance"], -2)

    updated = {
        "setting_key": settings.get("setting_key", "active"),
        "weight_version": f"{settings.get('weight_version', 'weights-v1')}-rev1",
        "impact_weights_json": compact_json(normalize(updated_impact)),
        "relevance_weights_json": compact_json(normalize(updated_relevance)),
        "priority_weights_json": compact_json(normalize(updated_priority)),
        "thresholds_json": compact_json(thresholds),
        "source_weight_overrides_json": settings.get("source_weight_overrides_json", "{}"),
        "keyword_weight_overrides_json": settings.get("keyword_weight_overrides_json", "{}"),
        "last_adjust_reason": f"feedback positive={summary['positive']} negative={summary['negative']} stale={summary['stale']} duplicate={summary['duplicate']}",
        "last_adjust_source": "feedback-table",
        "updated_at": utc_now().replace("T", " ").replace("Z", ""),
    }
    return updated


def main() -> None:
    parser = argparse.ArgumentParser(description="Apply bounded learning updates from feedback.")
    parser.add_argument("--settings", required=True, help="Path to settings JSON file.")
    parser.add_argument("--feedback", required=True, help="Path to feedback JSON file.")
    parser.add_argument("--output", help="Optional output path.")
    args = parser.parse_args()

    settings = json.loads(Path(args.settings).read_text(encoding="utf-8"))
    feedback_payload = json.loads(Path(args.feedback).read_text(encoding="utf-8"))
    feedback_items = feedback_payload if isinstance(feedback_payload, list) else feedback_payload.get("items", [])
    payload = apply_feedback(settings, feedback_items)
    rendered = json.dumps(payload, ensure_ascii=False, indent=2)
    if args.output:
        Path(args.output).write_text(rendered + "\n", encoding="utf-8")
        return
    print(rendered)


if __name__ == "__main__":
    main()
