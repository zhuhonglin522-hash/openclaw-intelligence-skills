from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from build_queries import build_queries
from manage_base import ensure_base_schema, write_customer_payload, write_events, write_raw_results, write_run_payload
from normalize_results import load_profile, normalize_results
from pci_types import DEFAULT_SETTINGS_ROW, CustomerProfile, EventRecord, RawResult, compact_json, hash_key, utc_now
from score_events import score_events


def load_raw_results(path: str) -> list[dict[str, Any]]:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def build_run_id(profile: CustomerProfile) -> str:
    return f"run-{profile.customer_key}-{hash_key(profile.company_name, utc_now())}"


def top_events(events: list[EventRecord]) -> list[EventRecord]:
    shortlisted = [event for event in events if event.priority_level in {"P0", "P1"}]
    return shortlisted[:5] if shortlisted else events[:3]


def render_card_summary(profile: CustomerProfile, events: list[EventRecord]) -> str:
    lines = [f"# {profile.company_name} 拜访前情报摘要", ""]
    for index, event in enumerate(events, start=1):
        lines.append(
            f"{index}. [{event.priority_level}] {event.event_title} | impact={event.impact_score} relevance={event.relevance_score} priority={event.priority_score}"
        )
        lines.append(f"   - 影响：{event.impact_summary}")
        lines.append(f"   - 跟进：{event.suggested_follow_up}")
        lines.append(f"   - 来源：{event.source_name} {event.source_url}")
    return "\n".join(lines)


def render_report(profile: CustomerProfile, events: list[EventRecord], queries: list[dict[str, Any]]) -> str:
    lines = [
        f"# {profile.company_name} 情报包",
        "",
        "## 客户画像",
        f"- 行业：{profile.industry}",
        f"- 地区：{profile.region}",
        f"- 别名：{', '.join(profile.aliases) or '无'}",
        f"- 已知关键人：{', '.join(profile.known_people) or '无'}",
        f"- 重点主题：{', '.join(profile.focus_topics) or '无'}",
        "",
        "## Top Signals",
    ]
    for event in events:
        lines.extend(
            [
                f"### {event.priority_level} | {event.event_title}",
                f"- 分类：{event.signal_category}",
                f"- 摘要：{event.normalized_summary}",
                f"- 评分：impact={event.impact_score}, relevance={event.relevance_score}, priority={event.priority_score}",
                f"- 评分解释：{event.ranking_reason}",
                f"- 建议对象：{', '.join(event.suggested_target_roles)}",
                f"- 建议切入：{event.suggested_business_angle}",
                f"- 跟进动作：{event.suggested_follow_up}",
                f"- 来源：{event.source_name} {event.source_url}",
                "",
            ]
        )
    lines.extend(
        [
            "## 观察池",
            f"- 共生成 {len(queries)} 条查询模板，可用于补充搜索与复查。",
        ]
    )
    return "\n".join(lines).strip()


def raw_result_payloads(run_id: str, profile: CustomerProfile, items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    payloads = []
    for item in items:
        raw = RawResult.from_dict(item)
        payloads.append(
            {
                "raw_result_key": f"raw-{hash_key(run_id, raw.title, raw.url)}",
                "run_id": run_id,
                "customer_key": profile.customer_key,
                "title": raw.title,
                "summary": raw.summary,
                "url": raw.url,
                "source_name": raw.source_name,
                "published_date": raw.published_date,
                "matched_keywords_json": compact_json(raw.matched_keywords),
                "snippet": raw.snippet,
            }
        )
    return payloads


def event_payloads(run_id: str, profile: CustomerProfile, events: list[EventRecord]) -> list[dict[str, Any]]:
    payloads = []
    for event in events:
        payloads.append(
            {
                "event_id": event.event_id,
                "run_id": run_id,
                "customer_key": profile.customer_key,
                "event_title": event.event_title,
                "signal_category": event.signal_category,
                "signal_subcategory": event.signal_subcategory,
                "source_name": event.source_name,
                "source_type": event.source_type,
                "source_url": event.source_url,
                "published_date": event.published_date,
                "normalized_summary": event.normalized_summary,
                "impact_score": event.impact_score,
                "relevance_score": event.relevance_score,
                "priority_score": event.priority_score,
                "priority_level": event.priority_level,
                "confidence_label": event.confidence_label,
                "impact_direction": event.impact_direction,
                "suggested_target_roles_json": compact_json(event.suggested_target_roles),
                "suggested_business_angle": event.suggested_business_angle,
                "suggested_follow_up": event.suggested_follow_up,
                "ranking_reason": event.ranking_reason,
                "score_breakdown_json": compact_json(event.score_breakdown),
            }
        )
    return payloads


def customer_payload(profile: CustomerProfile, run_id: str) -> dict[str, Any]:
    return {
        "customer_key": profile.customer_key,
        "company_name": profile.company_name,
        "industry": profile.industry,
        "region": profile.region,
        "aliases_json": compact_json(profile.aliases),
        "known_people_json": compact_json(profile.known_people),
        "focus_topics_json": compact_json(profile.focus_topics),
        "followup_notes": profile.followup_notes,
        "latest_run_id": run_id,
        "latest_run_at": utc_now().replace("T", " ").replace("Z", ""),
    }


def run_payload(
    run_id: str,
    profile: CustomerProfile,
    card_summary_markdown: str,
    report_markdown: str,
    created_base: bool,
    base_token: str,
    base_url: str,
    write_summary: dict[str, Any],
) -> dict[str, Any]:
    return {
        "run_id": run_id,
        "customer_key": profile.customer_key,
        "company_name": profile.company_name,
        "status": "completed" if not write_summary.get("errors") else "partial",
        "input_json": compact_json(profile.as_dict()),
        "card_summary_markdown": card_summary_markdown,
        "report_markdown": report_markdown,
        "weight_version": DEFAULT_SETTINGS_ROW["weight_version"],
        "created_base": created_base,
        "base_token": base_token,
        "base_url": base_url,
        "write_summary_json": compact_json(write_summary),
        "run_at": utc_now().replace("T", " ").replace("Z", ""),
    }


def execute_pipeline(
    input_path: str,
    raw_results_path: str,
    write_feishu: bool,
    base_name: str,
    base_token: str | None = None,
) -> dict[str, Any]:
    profile = load_profile(input_path)
    raw_payload = load_raw_results(raw_results_path)
    queries = build_queries(profile)
    events = score_events(profile, normalize_results(profile, raw_payload))
    shortlisted = top_events(events)
    run_id = build_run_id(profile)
    card_summary_markdown = render_card_summary(profile, shortlisted)
    report_markdown = render_report(profile, shortlisted, queries)

    created_base = False
    resolved_base_token = base_token or ""
    base_url = ""
    write_summary: dict[str, Any] = {"errors": [], "created_tables": [], "records": {}}

    if write_feishu:
        try:
            schema_result = ensure_base_schema(base_name, base_token)
            created_base = schema_result["created_base"]
            resolved_base_token = schema_result["base_token"]
            base_url = schema_result["base_url"]
            write_summary["created_tables"] = schema_result["created_tables"]
            write_summary["records"] = {
                "raw_results": len(raw_payload),
                "events": len(events),
            }
            write_customer_payload(resolved_base_token, customer_payload(profile, run_id))
            write_run_payload(
                resolved_base_token,
                run_payload(run_id, profile, card_summary_markdown, report_markdown, created_base, resolved_base_token, base_url, write_summary),
            )
            write_raw_results(resolved_base_token, raw_result_payloads(run_id, profile, raw_payload))
            write_events(resolved_base_token, event_payloads(run_id, profile, events))
        except Exception as exc:  # noqa: BLE001
            write_summary["errors"].append(str(exc))

    return {
        "run_id": run_id,
        "customer_profile": profile.as_dict(),
        "created_base": created_base,
        "base_token": resolved_base_token,
        "base_url": base_url,
        "top_events": [event.as_dict() for event in shortlisted],
        "card_summary_markdown": card_summary_markdown,
        "report_markdown": report_markdown,
        "write_summary": write_summary,
        "weight_version": DEFAULT_SETTINGS_ROW["weight_version"],
        "queries": queries,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the customer intelligence pipeline.")
    parser.add_argument("--input", required=True, help="Path to customer input JSON.")
    parser.add_argument("--raw-results", required=True, help="Path to raw results JSON.")
    parser.add_argument("--output", required=True, help="Path to output JSON.")
    parser.add_argument("--write-feishu", action="store_true", help="Write results into Feishu Base.")
    parser.add_argument("--base-name", default="Previsit Customer Intelligence", help="Base name when creating a new Base.")
    parser.add_argument("--base-token", help="Existing Base token.")
    args = parser.parse_args()

    payload = execute_pipeline(args.input, args.raw_results, args.write_feishu, args.base_name, args.base_token)
    Path(args.output).write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
