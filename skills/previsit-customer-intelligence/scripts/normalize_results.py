from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from pci_types import CATEGORY_RULES, CustomerProfile, EventRecord, RawResult, SOURCE_HINTS, SOURCE_SCORES, hash_key


def load_profile(path: str) -> CustomerProfile:
    payload = json.loads(Path(path).read_text(encoding="utf-8"))
    return CustomerProfile(
        company_name=payload["company_name"],
        industry=payload["industry"],
        region=payload["region"],
        aliases=list(payload.get("aliases", []) or []),
        known_people=list(payload.get("known_people", []) or []),
        focus_topics=list(payload.get("focus_topics", []) or []),
        followup_notes=payload.get("followup_notes", "") or "",
    )


def detect_source_type(url: str) -> str:
    lowered = url.lower()
    for source_type, hints in SOURCE_HINTS.items():
        if any(hint in lowered for hint in hints):
            return source_type
    if lowered.startswith("https://") or lowered.startswith("http://"):
        return "third_party"
    return "low_confidence"


def classify_event(text: str) -> tuple[str, str]:
    lowered = text.lower()
    for category, keywords in CATEGORY_RULES.items():
        if any(keyword in lowered for keyword in keywords):
            return category, keywords[0]
    return "company_profile", "company update"


def confidence_label(score: int) -> str:
    if score >= 85:
        return "high"
    if score >= 60:
        return "medium"
    return "low"


def dedupe_results(results: list[RawResult]) -> list[RawResult]:
    deduped: dict[str, RawResult] = {}
    for item in results:
        key = item.dedupe_key()
        if key not in deduped:
            deduped[key] = item
            continue
        existing = deduped[key]
        if len(item.summary) + len(item.snippet) > len(existing.summary) + len(existing.snippet):
            deduped[key] = item
    return list(deduped.values())


def normalize_results(profile: CustomerProfile, raw_payload: list[dict[str, Any]]) -> list[EventRecord]:
    raw_results = dedupe_results([RawResult.from_dict(item) for item in raw_payload])
    events: list[EventRecord] = []
    aliases = {profile.company_name.lower(), *(alias.lower() for alias in profile.aliases)}

    for result in raw_results:
        combined = " ".join(
            [
                result.title,
                result.summary,
                result.snippet,
                " ".join(result.matched_keywords),
            ]
        ).strip()
        category, subcategory = classify_event(combined)
        source_type = detect_source_type(result.url)
        confidence_score = SOURCE_SCORES[source_type]
        excerpt = result.snippet or result.summary or result.title
        hostname = urlparse(result.url).netloc or result.source_name
        canonical_company = profile.company_name
        for alias in aliases:
            if alias and alias in combined.lower():
                canonical_company = profile.company_name
                break
        events.append(
            EventRecord(
                event_id=f"evt-{hash_key(result.title, result.published_date, hostname)}",
                company_name=canonical_company,
                event_title=result.title,
                normalized_summary=f"{result.title}. {result.summary}".strip(),
                signal_category=category,
                signal_subcategory=subcategory,
                event_type=category,
                event_date=result.published_date,
                published_date=result.published_date,
                source_name=result.source_name or hostname,
                source_type=source_type,
                source_url=result.url,
                raw_excerpt=excerpt,
                confidence_score=confidence_score,
                confidence_label=confidence_label(confidence_score),
                matched_keywords=result.matched_keywords,
            )
        )
    return events


def main() -> None:
    parser = argparse.ArgumentParser(description="Normalize raw customer intelligence results.")
    parser.add_argument("--input", required=True, help="Path to customer input JSON.")
    parser.add_argument("--raw-results", required=True, help="Path to raw results JSON.")
    parser.add_argument("--output", help="Optional output path. Defaults to stdout.")
    args = parser.parse_args()

    profile = load_profile(args.input)
    raw_payload = json.loads(Path(args.raw_results).read_text(encoding="utf-8"))
    payload = {
        "customer_profile": profile.as_dict(),
        "events": [event.as_dict() for event in normalize_results(profile, raw_payload)],
    }
    rendered = json.dumps(payload, ensure_ascii=False, indent=2)
    if args.output:
        Path(args.output).write_text(rendered + "\n", encoding="utf-8")
        return
    print(rendered)


if __name__ == "__main__":
    main()
