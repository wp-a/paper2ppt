import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "scripts"))
from narrative_audit import check_slide, get_slides


class NarrativeAuditTests(unittest.TestCase):
    def test_bad_distribution_evidence_and_number_context(self):
        slide = {
            "title": "Bad result",
            "kind": "result",
            "claim": "multi-hop is hardest",
            "evidence_shown": "task distribution",
            "source": "Figure 1",
            "limit": "counts only",
            "chart_type": "distribution",
            "numbers": [{"value": 34}],
        }
        errors, _ = check_slide(1, slide)
        self.assertTrue(any("distribution chart" in item for item in errors))
        self.assertTrue(any("lacks metric" in item for item in errors))

    def test_good_slide_passes(self):
        path = Path(__file__).parent / "fixtures" / "fintrace_slide_plan_good.json"
        document = json.loads(path.read_text(encoding="utf-8"))
        errors = []
        for index, slide in enumerate(get_slides(document), 1):
            errors.extend(check_slide(index, slide)[0])
        self.assertEqual(errors, [])


if __name__ == "__main__":
    unittest.main()
