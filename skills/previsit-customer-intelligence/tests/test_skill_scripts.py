from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS))

from apply_feedback import apply_feedback  # noqa: E402
from build_queries import build_queries, load_profile  # noqa: E402
from normalize_results import normalize_results  # noqa: E402
from pci_types import DEFAULT_SETTINGS_ROW  # noqa: E402
from run_pipeline import execute_pipeline  # noqa: E402
from score_events import score_events  # noqa: E402


class SkillScriptsTest(unittest.TestCase):
    def setUp(self) -> None:
        self.profile = load_profile(str(ROOT / "examples" / "sample_input.json"))
        self.raw_results = json.loads((ROOT / "examples" / "sample_raw_results.json").read_text(encoding="utf-8"))

    def test_build_queries_has_multiple_categories(self) -> None:
        queries = build_queries(self.profile)
        categories = {item["category"] for item in queries}
        self.assertIn("technology", categories)
        self.assertIn("hiring", categories)
        self.assertGreater(len(queries), 10)

    def test_normalize_results_dedupes_duplicates(self) -> None:
        events = normalize_results(self.profile, self.raw_results)
        self.assertEqual(len(events), 3)
        self.assertEqual(events[0].company_name, "NovaCloud Holdings")

    def test_score_events_assigns_priority(self) -> None:
        events = score_events(self.profile, normalize_results(self.profile, self.raw_results))
        self.assertGreaterEqual(events[0].priority_score, events[-1].priority_score)
        self.assertIn(events[0].priority_level, {"P0", "P1", "P2", "P3"})
        self.assertTrue(events[0].suggested_target_roles)

    def test_apply_feedback_updates_version_and_weights(self) -> None:
        feedback = [
            {"adopted": True, "converted_to_opportunity": False},
            {"marked_invalid": True, "marked_outdated": True},
        ]
        updated = apply_feedback(DEFAULT_SETTINGS_ROW, feedback)
        self.assertNotEqual(updated["weight_version"], DEFAULT_SETTINGS_ROW["weight_version"])
        self.assertIn("last_adjust_reason", updated)
        self.assertIn("updated_at", updated)

    def test_execute_pipeline_returns_contract(self) -> None:
        payload = execute_pipeline(
            str(ROOT / "examples" / "sample_input.json"),
            str(ROOT / "examples" / "sample_raw_results.json"),
            False,
            "Previsit Customer Intelligence",
        )
        self.assertIn("run_id", payload)
        self.assertTrue(payload["top_events"])
        self.assertIn("card_summary_markdown", payload)
        self.assertIn("report_markdown", payload)


if __name__ == "__main__":
    unittest.main()
