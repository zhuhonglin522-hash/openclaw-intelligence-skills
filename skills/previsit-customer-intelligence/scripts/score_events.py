from __future__ import annotations

import argparse
import json
from datetime import date, datetime
from pathlib import Path

from pci_types import (
    IMPACT_WEIGHTS,
    PRIORITY_THRESHOLDS,
    PRIORITY_WEIGHTS,
    RELEVANCE_WEIGHTS,
    CustomerProfile,
    EventRecord,
)
from normalize_results import load_profile, normalize_results


EVENT_STRENGTH_BASE = {
    "procurement": 95,
    "investment": 88,
    "management": 80,
    "risk": 90,
    "hiring": 78,
    "technology": 82,
    "compliance": 86,
    "organization": 75,
    "strategy": 74,
    "launch": 72,
    "expansion": 70,
    "finance": 76,
    "ecosystem": 68,
    "people": 58,
    "r_and_d": 62,
    "company_profile": 45,
}


def weighted_score(dimensions: dict[str, int], weights: dict[str, int]) -> int:
    total = 0.0
    total_weight = sum(weights.values())
    for key, weight in weights.items():
        total += dimensions[key] * (weight / total_weight)
    return int(round(total))


def parse_date(value: str) -> date | None:
    for fmt in ("%Y-%m-%d", "%Y-%m-%d %H:%M:%S"):
        try:
            return datetime.strptime(value, fmt).date()
        except ValueError:
            continue
    return None


def recency_score(published_date: str) -> int:
    parsed = parse_date(published_date)
    if parsed is None:
        return 40
    days = max((date.today() - parsed).days, 0)
    if days <= 7:
        return 95
    if days <= 30:
        return 80
    if days <= 90:
        return 60
    return 35


def infer_roles(event: EventRecord) -> list[str]:
    mapping = {
        "technology": ["CTO", "CIO", "Data Platform Lead"],
        "hiring": ["HRBP", "Hiring Manager", "Data Leader"],
        "procurement": ["Procurement Lead", "IT Director"],
        "compliance": ["Compliance Lead", "Security Lead", "Legal"],
        "management": ["CEO Office", "Business Unit Leader"],
        "risk": ["Operations Lead", "Security Lead", "Customer Support Head"],
    }
    return mapping.get(event.signal_category, ["Account Owner", "Business Sponsor"])


def impact_direction(event: EventRecord) -> str:
    if event.signal_category in {"risk", "finance", "compliance"}:
        return "negative"
    if event.signal_category in {"launch", "investment", "expansion", "strategy", "technology"}:
        return "positive"
    return "neutral"


def score_impact(event: EventRecord, profile: CustomerProfile) -> tuple[int, dict[str, int]]:
    exposure = 80 if profile.region.lower() in event.raw_excerpt.lower() or profile.region.lower() in event.normalized_summary.lower() else 65
    directness = 85 if event.signal_category in {"procurement", "hiring", "risk", "technology", "compliance"} else 65
    dimensions = {
        "event_strength": EVENT_STRENGTH_BASE.get(event.signal_category, 55),
        "customer_exposure": exposure,
        "transmission_directness": directness,
        "timeliness": recency_score(event.published_date),
        "credibility": event.confidence_score,
    }
    return weighted_score(dimensions, IMPACT_WEIGHTS), dimensions


def score_relevance(event: EventRecord, profile: CustomerProfile) -> tuple[int, dict[str, int]]:
    summary_lower = event.normalized_summary.lower()
    industry_match = 90 if profile.industry.lower() in summary_lower else 70
    scenario_keywords = [topic.lower() for topic in profile.focus_topics]
    scenario_match = 85 if any(topic in summary_lower for topic in scenario_keywords) else 60
    strategic_match = 80 if event.signal_category in {"strategy", "technology", "compliance", "expansion"} else 62
    role_match = 88 if event.signal_category in {"technology", "hiring", "procurement", "risk"} else 60
    timing_match = recency_score(event.published_date)
    dimensions = {
        "industry_match": industry_match,
        "scenario_match": scenario_match,
        "strategic_match": strategic_match,
        "role_match": role_match,
        "timing_match": timing_match,
    }
    return weighted_score(dimensions, RELEVANCE_WEIGHTS), dimensions


def score_priority(event: EventRecord) -> tuple[int, dict[str, int]]:
    urgency = max(recency_score(event.published_date), 90 if event.signal_category in {"procurement", "risk", "hiring"} else 50)
    trust = event.confidence_score
    actionability = 88 if event.signal_category in {"procurement", "technology", "hiring", "risk", "compliance"} else 62
    dimensions = {
        "impact": event.impact_score,
        "relevance": event.relevance_score,
        "urgency": urgency,
        "trust": trust,
        "actionability": actionability,
    }
    return weighted_score(dimensions, PRIORITY_WEIGHTS), dimensions


def priority_level(score: int) -> str:
    if score >= PRIORITY_THRESHOLDS["P0"]:
        return "P0"
    if score >= PRIORITY_THRESHOLDS["P1"]:
        return "P1"
    if score >= PRIORITY_THRESHOLDS["P2"]:
        return "P2"
    return "P3"


def enrich_event(event: EventRecord, profile: CustomerProfile) -> EventRecord:
    impact, impact_dims = score_impact(event, profile)
    relevance, relevance_dims = score_relevance(event, profile)
    event.impact_score = impact
    event.relevance_score = relevance
    priority, priority_dims = score_priority(event)
    event.priority_score = priority
    event.priority_level = priority_level(priority)
    event.impact_direction = impact_direction(event)
    event.suggested_target_roles = infer_roles(event)
    event.impact_reason = f"{event.signal_category} signal with {event.confidence_label} confidence and recency score {impact_dims['timeliness']}."
    event.impact_summary = f"This event likely affects {profile.company_name}'s near-term planning in {profile.region}."
    event.matched_reason = f"Matched against industry={profile.industry}, topics={', '.join(profile.focus_topics) or 'none'}, region={profile.region}."
    event.suggested_business_angle = (
        "Use the event as a bridge to discuss platform, governance, and near-term execution priorities."
    )
    event.suggested_follow_up = (
        f"Contact {event.suggested_target_roles[0]} with a point of view on {event.signal_category.replace('_', ' ')} within 3 business days."
    )
    event.ranking_reason = f"Priority {event.priority_level} because impact={impact}, relevance={relevance}, actionability={priority_dims['actionability']}."
    event.score_breakdown = {
        "impact": impact_dims,
        "relevance": relevance_dims,
        "priority": priority_dims,
    }
    return event


def score_events(profile: CustomerProfile, events: list[EventRecord]) -> list[EventRecord]:
    enriched = [enrich_event(event, profile) for event in events]
    return sorted(enriched, key=lambda item: item.priority_score, reverse=True)


def main() -> None:
    parser = argparse.ArgumentParser(description="Score customer intelligence events.")
    parser.add_argument("--input", required=True, help="Path to customer input JSON.")
    parser.add_argument("--raw-results", required=True, help="Path to raw results JSON.")
    parser.add_argument("--output", help="Optional output path. Defaults to stdout.")
    args = parser.parse_args()

    profile = load_profile(args.input)
    raw_payload = json.loads(Path(args.raw_results).read_text(encoding="utf-8"))
    events = score_events(profile, normalize_results(profile, raw_payload))
    payload = {
        "customer_profile": profile.as_dict(),
        "events": [event.as_dict() for event in events],
    }
    rendered = json.dumps(payload, ensure_ascii=False, indent=2)
    if args.output:
        Path(args.output).write_text(rendered + "\n", encoding="utf-8")
        return
    print(rendered)


if __name__ == "__main__":
    main()
