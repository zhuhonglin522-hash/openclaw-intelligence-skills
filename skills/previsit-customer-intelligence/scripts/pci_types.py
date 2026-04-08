from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any
import hashlib
import json
import re


IMPACT_WEIGHTS = {
    "event_strength": 30,
    "customer_exposure": 25,
    "transmission_directness": 20,
    "timeliness": 15,
    "credibility": 10,
}

RELEVANCE_WEIGHTS = {
    "industry_match": 25,
    "scenario_match": 20,
    "strategic_match": 20,
    "role_match": 15,
    "timing_match": 20,
}

PRIORITY_WEIGHTS = {
    "impact": 30,
    "relevance": 30,
    "urgency": 15,
    "trust": 10,
    "actionability": 15,
}

PRIORITY_THRESHOLDS = {
    "P0": 85,
    "P1": 70,
    "P2": 50,
}


CATEGORY_RULES = {
    "company_profile": ["about", "company profile", "employees", "founded", "subsidiary", "listed"],
    "strategy": ["strategy", "roadmap", "expansion", "transformation", "ai", "platform"],
    "investment": ["funding", "acquisition", "merger", "ipo", "buyback"],
    "management": ["appointed", "resigned", "joined", "board", "ceo", "cfo", "cto", "chief"],
    "organization": ["center", "office", "division", "restructure", "team"],
    "hiring": ["hiring", "job", "role", "director", "manager", "data", "security", "cloud"],
    "technology": ["architecture", "migration", "cloud", "platform", "model", "erp", "crm", "api"],
    "procurement": ["tender", "rfp", "rfq", "procurement", "award", "contract"],
    "ecosystem": ["partnership", "alliance", "ecosystem", "integrate", "joint"],
    "finance": ["revenue", "margin", "cash", "layoffs", "earnings", "efficiency"],
    "compliance": ["regulation", "policy", "compliance", "notice", "penalty", "guidance"],
    "expansion": ["global", "regional", "office", "localization", "cross-border", "overseas"],
    "launch": ["launch", "release", "beta", "go-live", "rollout", "pilot"],
    "risk": ["outage", "breach", "incident", "complaint", "fine", "recall"],
    "people": ["interview", "keynote", "speaker", "podcast", "author", "opinion"],
    "r_and_d": ["patent", "repository", "commit", "star", "fork", "open source"],
}

SOURCE_HINTS = {
    "regulatory": [".gov", "sec.gov", "sam.gov", "sgx.com", "imda.gov.sg"],
    "official": ["investor.", "careers.", "about.", "/news", "/press", ".example"],
    "marketplace": ["linkedin.com/jobs", "app.", "play.google.com"],
    "media": ["reuters.com", "bloomberg.com", "techcrunch.com"],
}

SOURCE_SCORES = {
    "regulatory": 100,
    "official": 95,
    "marketplace": 85,
    "media": 75,
    "third_party": 60,
    "low_confidence": 35,
}


def stable_slug(value: str) -> str:
    cleaned = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    return cleaned or "unknown"


def compact_json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def hash_key(*parts: str) -> str:
    joined = "||".join(part.strip().lower() for part in parts if part)
    return hashlib.sha1(joined.encode("utf-8")).hexdigest()[:12]


@dataclass
class CustomerProfile:
    company_name: str
    industry: str
    region: str
    aliases: list[str] = field(default_factory=list)
    known_people: list[str] = field(default_factory=list)
    focus_topics: list[str] = field(default_factory=list)
    followup_notes: str = ""

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)

    @property
    def customer_key(self) -> str:
        return stable_slug(self.company_name)


@dataclass
class RawResult:
    title: str
    summary: str
    url: str
    source_name: str
    published_date: str
    matched_keywords: list[str] = field(default_factory=list)
    snippet: str = ""

    @classmethod
    def from_dict(cls, value: dict[str, Any]) -> "RawResult":
        return cls(
            title=value.get("title", "").strip(),
            summary=value.get("summary", "").strip(),
            url=value.get("url", "").strip(),
            source_name=value.get("source_name", "").strip(),
            published_date=value.get("published_date", "").strip(),
            matched_keywords=list(value.get("matched_keywords", []) or []),
            snippet=value.get("snippet", "").strip(),
        )

    def dedupe_key(self) -> str:
        normalized_url = re.sub(r"[?#].*$", "", self.url.lower())
        if normalized_url:
            return normalized_url
        return hash_key(self.title, self.published_date)


@dataclass
class EventRecord:
    event_id: str
    company_name: str
    event_title: str
    normalized_summary: str
    signal_category: str
    signal_subcategory: str
    event_type: str
    event_date: str
    published_date: str
    source_name: str
    source_type: str
    source_url: str
    raw_excerpt: str
    confidence_score: int
    confidence_label: str
    matched_keywords: list[str]
    impact_score: int = 0
    relevance_score: int = 0
    priority_score: int = 0
    priority_level: str = "P3"
    impact_direction: str = "neutral"
    impact_reason: str = ""
    impact_summary: str = ""
    matched_reason: str = ""
    suggested_target_roles: list[str] = field(default_factory=list)
    suggested_business_angle: str = ""
    suggested_follow_up: str = ""
    ranking_reason: str = ""
    score_breakdown: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


BASE_SCHEMA = {
    "customers": {
        "primary_field": {"name": "customer_key", "type": "text"},
        "fields": [
            {"name": "company_name", "type": "text"},
            {"name": "industry", "type": "text"},
            {"name": "region", "type": "text"},
            {"name": "aliases_json", "type": "text"},
            {"name": "known_people_json", "type": "text"},
            {"name": "focus_topics_json", "type": "text"},
            {"name": "followup_notes", "type": "text"},
            {"name": "latest_run_id", "type": "text"},
            {"name": "latest_run_at", "type": "datetime"},
        ],
    },
    "search_runs": {
        "primary_field": {"name": "run_id", "type": "text"},
        "fields": [
            {"name": "customer_key", "type": "text"},
            {"name": "company_name", "type": "text"},
            {"name": "status", "type": "select", "multiple": False, "options": [{"name": "completed"}, {"name": "partial"}, {"name": "failed"}]},
            {"name": "input_json", "type": "text"},
            {"name": "card_summary_markdown", "type": "text"},
            {"name": "report_markdown", "type": "text"},
            {"name": "weight_version", "type": "text"},
            {"name": "created_base", "type": "checkbox"},
            {"name": "base_token", "type": "text"},
            {"name": "base_url", "type": "text"},
            {"name": "write_summary_json", "type": "text"},
            {"name": "run_at", "type": "datetime"},
        ],
    },
    "raw_results": {
        "primary_field": {"name": "raw_result_key", "type": "text"},
        "fields": [
            {"name": "run_id", "type": "text"},
            {"name": "customer_key", "type": "text"},
            {"name": "title", "type": "text"},
            {"name": "summary", "type": "text"},
            {"name": "url", "type": "text"},
            {"name": "source_name", "type": "text"},
            {"name": "published_date", "type": "datetime"},
            {"name": "matched_keywords_json", "type": "text"},
            {"name": "snippet", "type": "text"},
        ],
    },
    "events": {
        "primary_field": {"name": "event_id", "type": "text"},
        "fields": [
            {"name": "run_id", "type": "text"},
            {"name": "customer_key", "type": "text"},
            {"name": "event_title", "type": "text"},
            {"name": "signal_category", "type": "text"},
            {"name": "signal_subcategory", "type": "text"},
            {"name": "source_name", "type": "text"},
            {"name": "source_type", "type": "select", "multiple": False, "options": [{"name": "official"}, {"name": "regulatory"}, {"name": "marketplace"}, {"name": "media"}, {"name": "third_party"}, {"name": "low_confidence"}]},
            {"name": "source_url", "type": "text"},
            {"name": "published_date", "type": "datetime"},
            {"name": "normalized_summary", "type": "text"},
            {"name": "impact_score", "type": "number", "style": {"type": "plain", "precision": 0, "percentage": False, "thousands_separator": False}},
            {"name": "relevance_score", "type": "number", "style": {"type": "plain", "precision": 0, "percentage": False, "thousands_separator": False}},
            {"name": "priority_score", "type": "number", "style": {"type": "plain", "precision": 0, "percentage": False, "thousands_separator": False}},
            {"name": "priority_level", "type": "select", "multiple": False, "options": [{"name": "P0"}, {"name": "P1"}, {"name": "P2"}, {"name": "P3"}]},
            {"name": "confidence_label", "type": "select", "multiple": False, "options": [{"name": "high"}, {"name": "medium"}, {"name": "low"}]},
            {"name": "impact_direction", "type": "select", "multiple": False, "options": [{"name": "positive"}, {"name": "negative"}, {"name": "neutral"}]},
            {"name": "suggested_target_roles_json", "type": "text"},
            {"name": "suggested_business_angle", "type": "text"},
            {"name": "suggested_follow_up", "type": "text"},
            {"name": "ranking_reason", "type": "text"},
            {"name": "score_breakdown_json", "type": "text"},
        ],
    },
    "feedback": {
        "primary_field": {"name": "feedback_key", "type": "text"},
        "fields": [
            {"name": "run_id", "type": "text"},
            {"name": "event_id", "type": "text"},
            {"name": "customer_key", "type": "text"},
            {"name": "clicked", "type": "checkbox"},
            {"name": "opened", "type": "checkbox"},
            {"name": "adopted", "type": "checkbox"},
            {"name": "converted_to_opportunity", "type": "checkbox"},
            {"name": "marked_invalid", "type": "checkbox"},
            {"name": "marked_duplicate", "type": "checkbox"},
            {"name": "marked_outdated", "type": "checkbox"},
            {"name": "feedback_note", "type": "text"},
            {"name": "feedback_source", "type": "text"},
            {"name": "feedback_at", "type": "datetime"},
        ],
    },
    "settings": {
        "primary_field": {"name": "setting_key", "type": "text"},
        "fields": [
            {"name": "weight_version", "type": "text"},
            {"name": "impact_weights_json", "type": "text"},
            {"name": "relevance_weights_json", "type": "text"},
            {"name": "priority_weights_json", "type": "text"},
            {"name": "thresholds_json", "type": "text"},
            {"name": "source_weight_overrides_json", "type": "text"},
            {"name": "keyword_weight_overrides_json", "type": "text"},
            {"name": "last_adjust_reason", "type": "text"},
            {"name": "last_adjust_source", "type": "text"},
            {"name": "updated_at", "type": "datetime"},
        ],
    },
}


DEFAULT_SETTINGS_ROW = {
    "setting_key": "active",
    "weight_version": "weights-v1",
    "impact_weights_json": compact_json(IMPACT_WEIGHTS),
    "relevance_weights_json": compact_json(RELEVANCE_WEIGHTS),
    "priority_weights_json": compact_json(PRIORITY_WEIGHTS),
    "thresholds_json": compact_json(PRIORITY_THRESHOLDS),
    "source_weight_overrides_json": compact_json({}),
    "keyword_weight_overrides_json": compact_json({}),
    "last_adjust_reason": "bootstrap",
    "last_adjust_source": "system",
    "updated_at": utc_now().replace("T", " ").replace("Z", ""),
}
