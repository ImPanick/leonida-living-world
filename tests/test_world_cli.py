import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from leonida_living_world import Config
from leonida_living_world.world_scenario import WorldScenario


ROOT = Path(__file__).resolve().parents[1]
CONFIG = Config.load(ROOT / "configs/world.toml")


def cli(*args):
    return subprocess.run([sys.executable, "-m", "leonida_living_world", *map(str, args)], cwd=ROOT,
                          capture_output=True, text=True)


class WorldEntryTests(unittest.TestCase):
    def test_real_world_entry_point_checks_every_fixture(self):
        for fixture in sorted((ROOT / "examples/world").glob("*.json")):
            with self.subTest(fixture=fixture.name):
                result = cli("world", fixture, "--config", "configs/world.toml", "--check")
                self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
                report = json.loads(result.stdout)
                self.assertTrue(report["conservation_passed"])
                self.assertEqual(report["expectation_failures"], [])
                self.assertFalse(report["native_verified"])

    def test_world_cli_is_reproducible_across_processes(self):
        args = ("world", "examples/world/robbery_secondary_and_return.json", "--config", "configs/world.toml")
        first, second = cli(*args), cli(*args)
        self.assertEqual(first.returncode, 0, first.stderr)
        self.assertEqual(first.stdout, second.stdout)

    def test_default_off_world_cannot_generate_encounters_or_awards(self):
        result = cli("world", "examples/world/dealer_stash.json")
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(report["summary"]["transactions"], 0)
        self.assertEqual(report["summary"]["started"], 0)
        self.assertIsNone(report["inventory_after"])

    def test_invalid_world_inputs_fail_without_partial_stdout(self):
        baseline = json.loads((ROOT / "examples/world/dealer_stash.json").read_text())
        variants = [{**baseline, "native_verified": True}, {**baseline, "schema_version": True},
                    {**baseline, "seed": -1}, {**baseline, "expectations": {"summary": []}},
                    {**baseline, "frames": [{"id": "bad", "at_ms": 0, "completion_verified": True}]}]
        unknown_bag = copy.deepcopy(baseline)
        unknown_bag["bags"][0]["items"] = {"real_drug_label": 1}
        variants.append(unknown_bag)
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "bad.json"
            for raw in variants:
                with self.subTest(raw=raw.get("seed")):
                    path.write_text(json.dumps(raw))
                    result = cli("world", path, "--config", "configs/world.toml")
                    self.assertEqual(result.returncode, 2, result.stdout)
                    self.assertEqual(result.stdout, "")
                    self.assertNotIn("Traceback", result.stderr)

    def test_world_mismatch_reports_exact_count_and_nonzero_exit(self):
        raw = json.loads((ROOT / "examples/world/dealer_stash.json").read_text())
        raw["expectations"]["summary"]["transactions"] = 9
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "wrong.json"; path.write_text(json.dumps(raw))
            result = cli("world", path, "--config", "configs/world.toml", "--check")
            self.assertEqual(result.returncode, 1)
            self.assertIn("summary.transactions: expected 9, got 1", json.loads(result.stdout)["expectation_failures"])

    def test_profile_update_replay_through_real_parser_is_idempotent(self):
        raw = json.loads((ROOT / "examples/world/robbery_intervention.json").read_text())
        raw.pop("expectations")
        update = {**raw["districts"][0], "revision": 2, "activity": 0}
        frame = {"id": "update", "at_ms": 1000, "update": update}
        raw["frames"] = [raw["frames"][0], frame, copy.deepcopy(frame)]
        scenario = WorldScenario.from_dict(raw, CONFIG)
        self.assertEqual(len(scenario.frames), 3)
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "updates.json"; path.write_text(json.dumps(raw))
            result = cli("world", path, "--config", "configs/world.toml")
            self.assertEqual(result.returncode, 0, result.stderr)
            report = json.loads(result.stdout)
            self.assertEqual(report["steps"][-1]["status"], "duplicate")
            self.assertEqual(report["summary"]["transactions"], 0)

    def test_world_output_is_exclusive_json_and_preserves_existing_bytes(self):
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp) / "report.json"
            args = ("world", "examples/world/dealer_stash.json", "--config", "configs/world.toml", "--output", output)
            first = cli(*args)
            self.assertEqual(first.returncode, 0, first.stderr)
            original = output.read_bytes()
            self.assertEqual(cli(*args).returncode, 2)
            self.assertEqual(original, output.read_bytes())

    def test_unknown_world_config_and_false_native_claims_are_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            config = Path(temp) / "bad.toml"
            for text in ('[features]\ncrime_events=true\n', '[features]\nambient=true\nnative=true\n', '[world]\nmax_active=1000\n'):
                config.write_text(text)
                result = cli("world", "examples/world/dealer_stash.json", "--config", config)
                self.assertEqual(result.returncode, 2)
                self.assertEqual(result.stdout, "")


if __name__ == "__main__":
    unittest.main()
