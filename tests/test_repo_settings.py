import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

from repo_settings import (
    differences,
    ruleset_body,
    ruleset_differences,
    wanted,
)

CONFIG = json.loads((ROOT / "settings" / "pypi-repositories.json").read_text())
MAIN = CONFIG["standard"]["rulesets"][0]


class Settings(unittest.TestCase):
    def test_a_repository_keeps_its_own_values_and_the_rest_of_the_standard(
        self,
    ) -> None:
        ledfx = wanted(CONFIG["standard"], CONFIG["repositories"]["LedFx"])
        self.assertEqual(ledfx["environment"]["name"], "production")
        self.assertEqual(ledfx["environment"]["tags"], ["v*"])
        self.assertTrue(ledfx["repository"]["allow_squash_merge"])

    def test_release_ci_has_the_standard_without_an_environment(self) -> None:
        release_ci = wanted(CONFIG["standard"], CONFIG["repositories"]["release-ci"])
        self.assertIsNone(release_ci["environment"])
        self.assertEqual(release_ci["rulesets"], CONFIG["standard"]["rulesets"])

    def test_only_what_is_wanted_counts(self) -> None:
        self.assertEqual(differences({"a": 1}, {"a": 1, "b": 2}), [])
        self.assertEqual(differences({"a": [1, 2]}, {"a": [2, 1]}), [])
        self.assertEqual(differences({"a": 1}, {}), ["a: null, wanted 1"])

    def test_every_ruleset_is_the_same_as_itself(self) -> None:
        for ruleset in CONFIG["standard"]["rulesets"]:
            self.assertEqual(ruleset_differences(ruleset, ruleset_body(ruleset)), [])

    def test_a_missing_check_an_extra_rule_and_another_bypass_are_found(self) -> None:
        have = ruleset_body(MAIN)
        have["rules"][-1]["parameters"]["required_status_checks"].pop()
        have["rules"].append({"type": "required_linear_history"})
        have["bypass_actors"] = [
            {"actor_id": 1, "actor_type": "User", "bypass_mode": "exempt"}
        ]
        lines = "\n".join(ruleset_differences(MAIN, have))
        for part in (
            "bypass_actors",
            "required_linear_history",
            "Conventional PR title",
        ):
            self.assertIn(part, lines)

    def test_a_ruleset_that_is_not_there_is_missing(self) -> None:
        self.assertEqual(ruleset_differences(MAIN, None), ["ruleset 'main': missing"])


if __name__ == "__main__":
    unittest.main()
