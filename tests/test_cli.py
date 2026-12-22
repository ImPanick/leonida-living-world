import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]


def cli(*args, cwd=ROOT):
    return subprocess.run([sys.executable, "-m", "leonida_living_world", *map(str, args)],
                          cwd=cwd, capture_output=True, text=True)


class EntryPointTests(unittest.TestCase):
    def test_real_entry_point_checks_all_golden_scenarios(self):
        for path in sorted((ROOT / "examples").glob("*.json")):
            with self.subTest(path=path.name):
                result = cli("compare", path, "--config", ROOT / "configs/demo.toml", "--check")
                self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
                report = json.loads(result.stdout)
                self.assertEqual(report["expectation_failures"], [])
                self.assertFalse(report["native_verified"])
                self.assertEqual(report["baseline_kind"], "passive_harness_reference_not_observed_game")

    def test_repeated_real_cli_output_is_byte_identical(self):
        args = ("run", "examples/npc_crime.json", "--config", "configs/demo.toml")
        first, second = cli(*args), cli(*args)
        self.assertEqual(first.returncode, 0, first.stderr)
        self.assertEqual(first.stdout, second.stdout)

    def test_default_cli_run_enables_no_modules(self):
        result = cli("run", "examples/npc_crime.json")
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(report["summary"]["effects"], 0)
        self.assertFalse(any(report["features"].values()))

    def test_field_cards_are_unfilled_and_never_claim_native_observation(self):
        for name in ("greetings", "sidewalk", "collision", "witnesses", "protection", "ambient", "robbery", "stash"):
            result = cli("field-card", "--case", name)
            self.assertEqual(result.returncode, 0, result.stderr)
            card = json.loads(result.stdout)
            self.assertEqual(card["result"], "NOT_RUN")
            self.assertIsNone(card["baseline_observation"])
            self.assertIsNone(card["candidate_observation"])

    def test_output_is_new_json_only_and_cannot_overwrite_input_or_report(self):
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp) / "report.json"
            success = cli("field-card", "--case", "greetings", "--output", output)
            self.assertEqual(success.returncode, 0, success.stderr)
            self.assertEqual(success.stdout, "")
            original = output.read_bytes()
            again = cli("field-card", "--case", "sidewalk", "--output", output)
            self.assertEqual(again.returncode, 2)
            self.assertEqual(original, output.read_bytes())
            invalid = Path(temp) / "game.sav"
            refused = cli("run", "examples/npc_crime.json", "--output", invalid)
            self.assertEqual(refused.returncode, 2)
            self.assertFalse(invalid.exists())

    def test_malformed_or_invalid_input_produces_no_partial_report(self):
        with tempfile.TemporaryDirectory() as temp:
            source = Path(temp) / "bad.json"
            for content in ('{"schema_version": 1,', '{"schema_version":2}',
                            '{"schema_version":1,"schema_version":1}', '{"value": Infinity}'):
                source.write_text(content)
                result = cli("run", source)
                self.assertEqual(result.returncode, 2)
                self.assertEqual(result.stdout, "")
                self.assertIn("living-world:", result.stderr)

    def test_unknown_config_fields_are_errors(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "config.toml"
            path.write_text('[features]\nmagic = true\n')
            result = cli("run", "examples/npc_crime.json", "--config", path)
            self.assertEqual(result.returncode, 2)
            self.assertEqual(result.stdout, "")

    def test_comparison_failure_has_nonzero_exit_and_exact_mismatch(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "wrong.json"
            raw = json.loads((ROOT / "examples/harmless_repetition.json").read_text())
            raw["expectations"]["candidate"]["police_responses"] = 99
            path.write_text(json.dumps(raw))
            result = cli("compare", path, "--config", "configs/demo.toml", "--check")
            self.assertEqual(result.returncode, 1)
            report = json.loads(result.stdout)
            self.assertEqual(report["expectation_failures"], ["candidate.police_responses: expected 99, got 0"])

    def test_check_requires_expectations(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "unchecked.json"
            raw = json.loads((ROOT / "examples/npc_crime.json").read_text())
            raw.pop("expectations")
            path.write_text(json.dumps(raw))
            result = cli("compare", path, "--config", "configs/demo.toml", "--check")
            self.assertEqual(result.returncode, 2)
            self.assertEqual(result.stdout, "")


if __name__ == "__main__":
    unittest.main()
