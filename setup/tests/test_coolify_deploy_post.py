"""Coolify answers GET /api/v1/deploy with 405, so every trigger must be a POST."""

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


class CoolifyDeployTests(unittest.TestCase):
    def test_every_deploy_trigger_is_a_post(self):
        for rel in (".github/workflows/reusable-coolify-deploy.yml", "setup/deploy/local-replica/poll.sh"):
            text = (ROOT / rel).read_text(encoding="utf-8").replace("\\\n", " ")
            calls = [line for line in text.splitlines() if re.search(r"\bcurl\b.*/api/v1/deploy\?", line)]
            self.assertEqual(len(calls), 1, rel)
            self.assertIn("-X POST", calls[0], rel)


if __name__ == "__main__":
    unittest.main()
