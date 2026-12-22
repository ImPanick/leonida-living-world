from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from pathlib import Path
import sqlite3
import tempfile
import unittest

from leonida_living_world import Actor, Scene
from leonida_living_world.inventory import AtomicStash, Bag, Move, NativeUnavailable


SCENE = Scene("sim", "slot")
ACTORS = [Actor("a@1", "npc"), Actor("b@1", "npc", 1000), Actor("c@1", "player", 2000)]


def seeds():
    return [Bag("a", "a@1", "pocket", 20, {"fictional_credit": 5}),
            Bag("b", "b@1", "pocket", 20), Bag("c", "c@1", "stash", 20, {"fictional_credit": 2})]


class TransactionTests(unittest.TestCase):
    def setUp(self):
        self.stash = AtomicStash("slot", seeds())
        self.addCleanup(self.stash.close)

    def plan(self, op="op", encounter="enc", source="a", destination="b", quantity=1, outcome="loss", recovery=None):
        plan = self.stash.plan(op, encounter, [Move(source, destination, "fictional_credit", quantity)], outcome, recovery)
        self.stash.register(plan, SCENE, ["a@1", "b@1", "c@1"], 1000, 10000)
        return plan

    def complete(self, plan, at_ms=1000, scene=SCENE, actors=ACTORS):
        return self.stash.complete(plan, scene, actors, at_ms)

    def test_transfer_conserves_existing_items_and_records_revisions(self):
        before = self.stash.snapshot()
        receipt = self.complete(self.plan())
        after = self.stash.snapshot()
        self.assertEqual(receipt["status"], "committed")
        self.assertFalse(receipt["reward_minted"])
        self.assertEqual(before["totals"], after["totals"])
        self.assertEqual(after["bags"]["a"]["items"]["fictional_credit"], 4)
        self.assertEqual(after["bags"]["b"]["revision"], 1)
        self.assertEqual(after["operations"], 1)

    def test_duplicate_receipt_and_conflicting_operation_id_never_award_again(self):
        plan = self.plan()
        self.complete(plan)
        before = self.stash.snapshot()
        duplicate = self.complete(plan, 2000)
        self.assertTrue(duplicate["duplicate"])
        conflicting = replace(plan, moves=(Move("a", "b", "fictional_credit", 2),))
        self.assertEqual(self.complete(conflicting)["status"], "refused")
        self.assertEqual(before, self.stash.snapshot())

    def test_new_operation_cannot_reuse_consumed_completion(self):
        plan = self.plan()
        self.complete(plan)
        before = self.stash.snapshot()
        replay = replace(plan, operation_id="another_op")
        self.assertEqual(self.complete(replay)["status"], "refused")
        self.assertEqual(before, self.stash.snapshot())

    def test_unknown_or_cancelled_completion_cannot_transfer(self):
        plan = self.stash.plan("op", "unknown", [Move("a", "b", "fictional_credit", 1)])
        self.assertEqual(self.complete(plan)["status"], "refused")
        plan = self.plan()
        self.stash.cancel(plan.encounter_id)
        self.assertEqual(self.complete(plan)["status"], "refused")
        self.assertEqual(self.stash.snapshot()["operations"], 0)

    def test_early_expired_wrong_session_and_unsafe_evidence_are_refused(self):
        plan = self.plan()
        before = self.stash.snapshot()
        for at_ms, scene in ((999, SCENE), (10000, SCENE), (1000, replace(SCENE, session_id="other")),
                             (1000, replace(SCENE, save_slot="other")), (1000, replace(SCENE, mode="offline")),
                             (1000, replace(SCENE, mode="online")), (1000, replace(SCENE, mission_active=True))):
            with self.subTest(scene=scene, at_ms=at_ms):
                self.assertEqual(self.complete(plan, at_ms, scene)["status"], "refused")
                self.assertEqual(before, self.stash.snapshot())

    def test_missing_protected_or_reused_generation_cannot_complete(self):
        plan = self.plan()
        for changed in (ACTORS[1:], [replace(a, protected=True) if a.ref == "a@1" else a for a in ACTORS],
                        [replace(a, ref="a@2") if a.ref == "a@1" else a for a in ACTORS],
                        [replace(a, x_mm=7000) if a.ref == "c@1" else a for a in ACTORS]):
            self.assertEqual(self.complete(plan, actors=changed)["status"], "refused")
        self.assertEqual(self.stash.snapshot()["operations"], 0)

    def test_locality_checks_the_entire_group_diameter(self):
        plan = self.plan()
        actors = [replace(ACTORS[0], x_mm=-6000), ACTORS[1], replace(ACTORS[2], x_mm=6000)]
        self.assertEqual(self.complete(plan, actors=actors)["status"], "refused")

    def test_insufficient_inventory_is_not_created(self):
        before = self.stash.snapshot()
        result = self.complete(self.plan(quantity=6))
        self.assertEqual(result["status"], "refused")
        self.assertEqual(before, self.stash.snapshot())

    def test_existing_destination_and_correct_ownership_are_required(self):
        with self.assertRaises(ValueError):
            self.stash.plan("op", "enc", [Move("a", "missing_stash", "fictional_credit", 1)])
        plan = self.stash.plan("op", "enc", [Move("a", "b", "fictional_credit", 1)])
        self.stash.register(plan, SCENE, ["b@1", "c@1"], 1000, 5000)
        self.assertEqual(self.complete(plan)["status"], "refused")

    def test_capacity_failure_preserves_every_bag_and_revision(self):
        stash = AtomicStash("slot", [Bag("a", "a@1", "pocket", 10, {"fictional_credit": 2}),
                                     Bag("b", "b@1", "stash", 1, {"keepsake": 1})])
        self.addCleanup(stash.close)
        plan = stash.plan("op", "enc", [Move("a", "b", "fictional_credit", 1)])
        stash.register(plan, SCENE, ["a@1", "b@1"], 1000, 5000)
        before = stash.snapshot()
        self.assertEqual(stash.complete(plan, SCENE, ACTORS, 1000)["status"], "refused")
        self.assertEqual(before, stash.snapshot())

    def test_atomic_exchange_works_with_full_bags_using_net_capacity(self):
        stash = AtomicStash("slot", [Bag("a", "a@1", "stock", 2, {"fictional_contraband": 2}),
                                     Bag("b", "b@1", "pocket", 2, {"fictional_credit": 2})])
        self.addCleanup(stash.close)
        plan = stash.plan("op", "enc", [Move("a", "b", "fictional_contraband", 1), Move("b", "a", "fictional_credit", 1)])
        stash.register(plan, SCENE, ["a@1", "b@1"], 1000, 5000)
        before = stash.snapshot()
        self.assertEqual(stash.complete(plan, SCENE, ACTORS, 1000)["status"], "committed")
        self.assertEqual(before["totals"], stash.snapshot()["totals"])

    def test_failed_second_exchange_leg_rolls_back_first(self):
        moves = [Move("a", "b", "fictional_credit", 1), Move("b", "a", "fictional_contraband", 1)]
        plan = self.stash.plan("op", "enc", moves)
        self.stash.register(plan, SCENE, ["a@1", "b@1"], 1000, 5000)
        before = self.stash.snapshot()
        self.assertEqual(self.complete(plan)["status"], "refused")
        self.assertEqual(before, self.stash.snapshot())

    def test_stale_revision_cannot_spend_after_other_committed_operation(self):
        stale = self.plan()
        other = self.plan("other", "other_enc")
        self.complete(other)
        before = self.stash.snapshot()
        self.assertEqual(self.complete(stale)["status"], "refused")
        self.assertEqual(before, self.stash.snapshot())

    def test_concurrent_duplicate_completion_commits_once(self):
        plan = self.plan()
        with ThreadPoolExecutor(max_workers=8) as pool:
            receipts = list(pool.map(lambda _: self.complete(plan), range(8)))
        self.assertTrue(all(r["status"] == "committed" for r in receipts))
        self.assertEqual(sum(not r["duplicate"] for r in receipts), 1)
        self.assertEqual(self.stash.snapshot()["operations"], 1)

    def test_injected_sql_failure_rolls_back_inventory_claim_and_journal(self):
        plan = self.plan()
        before = self.stash.snapshot()
        self.stash.db.execute("CREATE TEMP TRIGGER fail_receipt BEFORE INSERT ON operations BEGIN SELECT RAISE(ABORT,'injected'); END")
        with self.assertRaises(sqlite3.IntegrityError):
            self.complete(plan)
        self.stash.db.execute("DROP TRIGGER fail_receipt")
        self.assertEqual(before, self.stash.snapshot())
        self.assertEqual(self.complete(plan)["status"], "committed")

    def test_property_claim_survives_secondary_loss_and_is_returned_once(self):
        original = self.plan()
        self.complete(original)
        second = self.plan("op2", "enc2", "b", "c", outcome="secondary_loss", recovery="enc")
        self.complete(second)
        self.assertEqual(self.stash.snapshot()["claims"]["enc"]["custodian_bag"], "c")
        restore = self.plan("op3", "enc3", "c", "a", outcome="restitution", recovery="enc")
        self.assertEqual(self.complete(restore)["status"], "committed")
        self.assertEqual(self.stash.snapshot()["claims"]["enc"]["remaining"], 0)
        repeated = self.plan("op4", "enc4", "c", "a", outcome="restitution", recovery="enc")
        self.assertEqual(self.complete(repeated)["status"], "refused")
        self.assertEqual(self.stash.snapshot()["bags"]["a"]["items"]["fictional_credit"], 5)

    def test_restitution_to_a_different_victim_or_unbacked_claim_is_refused(self):
        self.complete(self.plan())
        for destination, original in (("c", "enc"), ("a", "fictional_unknown")):
            plan = self.plan("wrong_" + destination, "enc_" + destination, "b", destination, outcome="restitution", recovery=original)
            before = self.stash.snapshot()
            self.assertEqual(self.complete(plan)["status"], "refused")
            self.assertEqual(before, self.stash.snapshot())

    def test_secondary_loss_requires_an_existing_stash(self):
        self.complete(self.plan())
        plan = self.plan("op2", "enc2", "b", "a", outcome="secondary_loss", recovery="enc")
        self.assertEqual(self.complete(plan)["status"], "refused")

    def test_lost_property_cannot_be_returned_to_another_owner(self):
        stash = AtomicStash("slot", [Bag("found", "a@1", "lost_property", 2, {"keepsake": 1}),
                                     Bag("pocket", "b@1", "pocket", 2)])
        self.addCleanup(stash.close)
        plan = stash.plan("op", "enc", [Move("found", "pocket", "keepsake", 1)], "return_property")
        stash.register(plan, SCENE, ["a@1", "b@1"], 1000, 5000)
        before = stash.snapshot()
        self.assertEqual(stash.complete(plan, SCENE, ACTORS, 1000)["status"], "refused")
        self.assertEqual(before, stash.snapshot())

    def test_npc_stash_is_not_a_player_stash_capability(self):
        self.complete(self.plan())
        plan = self.plan("op2", "enc2", "b", "c", outcome="secondary_loss", recovery="enc")
        actors = [replace(a, role="npc") if a.ref == "c@1" else a for a in ACTORS]
        self.assertEqual(self.complete(plan, actors=actors)["status"], "refused")

    def test_claim_cannot_be_split_or_reissued(self):
        self.complete(self.plan(quantity=2))
        partial = self.plan("op2", "enc2", "b", "c", quantity=1, outcome="secondary_loss", recovery="enc")
        self.assertEqual(self.complete(partial)["status"], "refused")
        self.assertEqual(self.stash.snapshot()["claims"]["enc"]["remaining"], 2)

    def test_journal_saturation_never_evicts_a_receipt(self):
        stash = AtomicStash("slot", seeds(), max_records=1)
        self.addCleanup(stash.close)
        plan = stash.plan("op", "enc", [Move("a", "b", "fictional_credit", 1)])
        stash.register(plan, SCENE, ["a@1", "b@1"], 1000, 5000)
        stash.complete(plan, SCENE, ACTORS, 1000)
        other = stash.plan("other", "other_enc", [Move("a", "b", "fictional_credit", 1)])
        with self.assertRaisesRegex(ValueError, "journal full"):
            stash.register(other, SCENE, ["a@1", "b@1"], 1000, 5000)
        self.assertTrue(stash.complete(plan, SCENE, ACTORS, 2000)["duplicate"])

    def test_native_capability_is_always_unavailable(self):
        adapter = NativeUnavailable()
        self.assertFalse(adapter.capabilities()["available"])
        self.assertEqual(adapter.complete(verified=True)["status"], "refused")


class PersistentLedgerTests(unittest.TestCase):
    def test_reopen_and_concurrent_connections_preserve_exactly_once_receipt(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "ledger.sqlite3"
            first = AtomicStash("slot", seeds(), path)
            plan = first.plan("op", "enc", [Move("a", "b", "fictional_credit", 1)], "loss")
            first.register(plan, SCENE, ["a@1", "b@1"], 1000, 5000)
            second = AtomicStash("slot", path=path, reopen=True)
            with ThreadPoolExecutor(max_workers=2) as pool:
                futures = [pool.submit(s.complete, plan, SCENE, ACTORS, 1000) for s in (first, second)]
                results = [f.result() for f in futures]
            self.assertEqual(sum(not r["duplicate"] for r in results), 1)
            first.close(); second.close()
            reopened = AtomicStash("slot", path=path, reopen=True)
            self.assertTrue(reopened.complete(plan, SCENE, ACTORS, 2000)["duplicate"])
            self.assertEqual(reopened.snapshot()["operations"], 1)
            reopened.close()

    def test_existing_ledger_cannot_be_reseeded_or_overwritten(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "ledger.sqlite3"
            first = AtomicStash("slot", seeds(), path); first.close()
            original = path.read_bytes()
            with self.assertRaises(FileExistsError):
                AtomicStash("slot", seeds(), path)
            with self.assertRaises(ValueError):
                AtomicStash("slot", seeds(), path, reopen=True)
            with self.assertRaises(ValueError):
                AtomicStash("other_slot", path=path, reopen=True)
            self.assertEqual(original, path.read_bytes())

    def test_foreign_schema_triggers_and_unsupported_version_fail_without_writes(self):
        for variant in ("foreign", "trigger", "version", "corrupt"):
            with self.subTest(variant=variant), tempfile.TemporaryDirectory() as temp:
                path = Path(temp) / "ledger.sqlite3"
                if variant == "corrupt":
                    path.write_bytes(b"not a sqlite database")
                elif variant == "foreign":
                    connection = sqlite3.connect(path); connection.execute("CREATE TABLE foreign_data(value)"); connection.close()
                else:
                    stash = AtomicStash("slot", seeds(), path); stash.close()
                    connection = sqlite3.connect(path)
                    if variant == "trigger":
                        connection.execute("CREATE TRIGGER unexpected AFTER INSERT ON operations BEGIN SELECT 1; END")
                    else:
                        connection.execute("PRAGMA user_version=2")
                    connection.close()
                original = path.read_bytes()
                with self.assertRaises((ValueError, sqlite3.Error)):
                    AtomicStash("slot", path=path, reopen=True)
                self.assertEqual(original, path.read_bytes())

    def test_symlink_and_nonledger_suffix_are_refused(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "game.sav"
            with self.assertRaises(ValueError):
                AtomicStash("slot", path=path)
            self.assertFalse(path.exists())
            target = Path(temp) / "target.sqlite3"; target.write_bytes(b"untouched")
            link = Path(temp) / "link.sqlite3"; link.symlink_to(target)
            with self.assertRaises(ValueError):
                AtomicStash("slot", path=link, reopen=True)
            self.assertEqual(target.read_bytes(), b"untouched")


if __name__ == "__main__":
    unittest.main()
