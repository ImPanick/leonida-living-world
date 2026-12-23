"""Finite, isolated synthetic props. No access to bags, saves, files or natives."""
from copy import deepcopy

from .model import identifier, integer, reference


class EncounterLoot:
    """Reserve + escrow + awarded == initial at every transition.

    No bag id can be supplied; receipts never evict. This is a synthetic ledger,
    not an AtomicStash or native reward adapter.
    """
    def __init__(self, initial=64, max_receipts=128):
        self.initial = integer(initial, "synthetic encounter stock", maximum=256)
        self.max_receipts = integer(max_receipts, "receipt capacity", minimum=1, maximum=256)
        self.reserve = self.initial
        self._escrow = {}
        self._receipts = {}

    def allocate(self, encounter):
        identifier(encounter, "encounter")
        if encounter in self._escrow or encounter in self._receipts:
            raise ValueError("synthetic encounter allocation already exists")
        if self.reserve < 1 or len(self._escrow) >= 8 or len(self._receipts) + len(self._escrow) >= self.max_receipts:
            return False
        self.reserve -= 1
        self._escrow[encounter] = 1
        return True

    def release(self, encounter):
        self.reserve += self._escrow.pop(encounter, 0)

    def award_verified_simulation(self, encounter, recipient):
        """Call after timed, local, generation-bound simulation revalidation.

        An award is a synthetic receipt, never a game item or player stash edit.
        NativeLootUnavailable refuses native requests in this release.
        """
        identifier(encounter, "encounter")
        reference(recipient)
        if encounter in self._receipts:
            if self._receipts[encounter]["recipient"] != recipient:
                raise ValueError("synthetic receipt recipient conflict")
            return {**deepcopy(self._receipts[encounter]), "duplicate": True}
        if encounter not in self._escrow:
            return {"status": "refused", "reason": "no_encounter_owned_prop"}
        quantity = self._escrow.pop(encounter)
        receipt = {"status": "committed", "encounter": encounter, "recipient": recipient,
                   "item": "synthetic_encounter_token", "quantity": quantity,
                   "evidence": "standalone_synthetic", "native_verified": False,
                   "player_stash_modified": False, "duplicate": False}
        self._receipts[encounter] = receipt
        return deepcopy(receipt)

    def snapshot(self):
        awarded = sum(row["quantity"] for row in self._receipts.values())
        return {"initial": self.initial, "reserve": self.reserve, "escrow": dict(self._escrow),
                "receipts": deepcopy(self._receipts), "awarded": awarded,
                "conserved": self.reserve + sum(self._escrow.values()) + awarded == self.initial}


class NativeLootUnavailable:
    def award(self, *args, **kwargs):
        return {"status": "refused", "reason": "supported_atomic_native_reward_binding_unavailable",
                "native_verified": False, "player_stash_modified": False}
