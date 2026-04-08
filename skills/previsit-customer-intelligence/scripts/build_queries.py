from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from pci_types import CATEGORY_RULES, CustomerProfile, hash_key


CATEGORY_SOURCE_HINTS = {
    "company_profile": "company website or investor relations",
    "strategy": "newsroom or investor relations",
    "investment": "regulatory filings or company newsroom",
    "management": "company announcements",
    "organization": "newsroom or careers page",
    "hiring": "careers page or LinkedIn Jobs",
    "technology": "engineering blog or product site",
    "procurement": "tender or procurement portals",
    "ecosystem": "partner announcements",
    "finance": "earnings releases",
    "compliance": "regulators or official notices",
    "expansion": "regional newsroom or jobs page",
    "launch": "product pages or release notes",
    "risk": "status page, support, or press",
    "people": "interviews, keynote agendas, podcasts",
    "r_and_d": "patent or repository pages",
}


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


def build_queries(profile: CustomerProfile) -> list[dict[str, Any]]:
    company_variants = [profile.company_name, *profile.aliases]
    focus_keywords = profile.focus_topics or []
    people = profile.known_people or []
    queries: list[dict[str, Any]] = []

    for category, keywords in CATEGORY_RULES.items():
        for keyword in keywords[:4]:
            for company in company_variants[:2]:
                query = f'"{company}" "{keyword}" "{profile.region}"'
                queries.append(
                    {
                        "query_id": f"{category}-{hash_key(company, keyword, profile.region)}",
                        "category": category,
                        "query": query,
                        "keywords": [keyword],
                        "rationale": f"Check whether {company} shows {category} signals related to {keyword}.",
                        "source_hint": CATEGORY_SOURCE_HINTS.get(category, "public web"),
                    }
                )
        for topic in focus_keywords[:3]:
            queries.append(
                {
                    "query_id": f"{category}-{hash_key(profile.company_name, category, topic)}",
                    "category": category,
                    "query": f'"{profile.company_name}" "{topic}" "{profile.industry}"',
                    "keywords": [topic],
                    "rationale": f"Connect the customer's focus topic {topic} to {category} signals.",
                    "source_hint": CATEGORY_SOURCE_HINTS.get(category, "public web"),
                }
            )
        for person in people[:2]:
            queries.append(
                {
                    "query_id": f"{category}-{hash_key(profile.company_name, person, category)}",
                    "category": category,
                    "query": f'"{profile.company_name}" "{person}" "{category}"',
                    "keywords": [person],
                    "rationale": f"Find people-related evidence that affects {category}.",
                    "source_hint": "official bio, interview, or conference agenda",
                }
            )

    deduped: dict[str, dict[str, Any]] = {}
    for item in queries:
        deduped[item["query"]] = item
    return list(deduped.values())


def main() -> None:
    parser = argparse.ArgumentParser(description="Build search queries for customer intelligence.")
    parser.add_argument("--input", required=True, help="Path to customer input JSON.")
    parser.add_argument("--output", help="Optional output path. Defaults to stdout.")
    args = parser.parse_args()

    profile = load_profile(args.input)
    payload = {
        "customer_profile": profile.as_dict(),
        "queries": build_queries(profile),
    }
    rendered = json.dumps(payload, ensure_ascii=False, indent=2)

    if args.output:
        Path(args.output).write_text(rendered + "\n", encoding="utf-8")
        return
    print(rendered)


if __name__ == "__main__":
    main()
