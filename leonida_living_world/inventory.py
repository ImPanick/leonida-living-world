"""Atomic fictional inventory simulation. No native gameplay adapter exists."""

from __future__ import annotations

from dataclasses import dataclass, field
from itertools import combinations
import json
import os
from pathlib import Path
import sqlite3
from threading import RLock
from types import MappingProxyType
from typing import Mapping

from .model import Actor, Scene, choice, identifier, integer, reference


ITEMS = ("fictional_credit", "fictional_contraband", "keepsake")
MAX_RECORDS = 512
SCHEMA = {
    "bags": "CREATE TABLE bags (id TEXT PRIMARY KEY, owner TEXT NOT NULL, kind TEXT NOT NULL, capacity INTEGER NOT NULL CHECK(capacity BETWEEN 1 AND 1000000), revision INTEGER NOT NULL CHECK(revision>=0))",
    "items": "CREATE TABLE items (bag TEXT NOT NULL REFERENCES bags(id), item TEXT NOT NULL CHECK(item IN ('fictional_credit','fictional_contraband','keepsake')), qty INTEGER NOT NULL CHECK(qty BETWEEN 1 AND 1000000), PRIMARY KEY(bag,item))",
    "authorizations": "CREATE TABLE authorizations (id TEXT PRIMARY KEY, payload TEXT NOT NULL CHECK(length(payload)<=8192), state TEXT NOT NULL CHECK(state IN ('active','cancelled','completed')), operation TEXT UNIQUE)",
    "operations": "CREATE TABLE operations (id TEXT PRIMARY KEY, fingerprint TEXT NOT NULL CHECK(length(fingerprint)<=8192), receipt TEXT NOT NULL CHECK(length(receipt)<=8192))",
    "claims": "CREATE TABLE claims (origin TEXT PRIMARY KEY REFERENCES authorizations(id), victim_bag TEXT NOT NULL REFERENCES bags(id), custodian_bag TEXT NOT NULL REFERENCES bags(id), item TEXT NOT NULL, remaining INTEGER NOT NULL CHECK(remaining BETWEEN 0 AND 1000000))",
}


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


@dataclass(frozen=True, slots=True)
class Bag:
    id: str
    owner: str
    kind: str
    capacity: int
    items: Mapping = field(default_factory=dict)

    def __post_init__(self):
        identifier(self.id, "bag id")
        reference(self.owner)
        choice(self.kind, {"pocket", "stock", "stash", "lost_property"}, "bag kind")
        integer(self.capacity, "bag capacity", minimum=1, maximum=1000000)
        if not isinstance(self.items, Mapping) or set(self.items) - set(ITEMS):
            raise ValueError("only fictional item labels are accepted")
        contents = {k: integer(v, "quantity", minimum=1, maximum=1000000) for k, v in self.items.items()}
        if sum(contents.values()) > self.capacity:
            raise ValueError("initial contents exceed bag capacity")
        object.__setattr__(self, "items", MappingProxyType(contents))


@dataclass(frozen=True, slots=True)
class Move:
    source: str
    destination: str
    item: str
    quantity: int

    def __post_init__(self):
        identifier(self.source, "source bag")
        identifier(self.destination, "destination bag")
        if self.source == self.destination:
            raise ValueError("transfer bags must differ")
        choice(self.item, ITEMS, "fictional item")
        integer(self.quantity, "quantity", minimum=1, maximum=1000000)

    def to_dict(self):
        return {"source": self.source, "destination": self.destination, "item": self.item, "quantity": self.quantity}


@dataclass(frozen=True, slots=True)
class Plan:
    operation_id: str
    encounter_id: str
    scope: str
    moves: tuple[Move, ...]
    revisions: Mapping
    outcome: str = "exchange"
    recovery_of: str | None = None

    def __post_init__(self):
        for value in (self.operation_id, self.encounter_id, self.scope):
            identifier(value)
        if not isinstance(self.moves, tuple) or not 1 <= len(self.moves) <= 4 or any(not isinstance(m, Move) for m in self.moves):
            raise ValueError("a plan needs 1..4 validated transfer legs")
        involved = {bag for move in self.moves for bag in (move.source, move.destination)}
        if not isinstance(self.revisions, Mapping) or set(self.revisions) != involved:
            raise ValueError("expected revisions must cover exactly the involved bags")
        revisions = {k: integer(v, "expected revision", maximum=10**9) for k, v in self.revisions.items()}
        object.__setattr__(self, "revisions", MappingProxyType(revisions))
        choice(self.outcome, {"exchange", "loss", "restitution", "secondary_loss", "return_property"}, "transaction outcome")
        if self.outcome in {"restitution", "secondary_loss"}:
            identifier(self.recovery_of, "original incident")
        elif self.recovery_of is not None:
            raise ValueError("only recovery outcomes reference an original incident")
        if self.outcome != "exchange" and len(self.moves) != 1:
            raise ValueError("property claims use one whole conserved transfer leg")

    def to_dict(self):
        return {"operation_id": self.operation_id, "encounter_id": self.encounter_id, "scope": self.scope,
                "moves": [m.to_dict() for m in self.moves], "revisions": dict(self.revisions),
                "outcome": self.outcome, "recovery_of": self.recovery_of}


class NativeUnavailable:
    """Fail-closed placeholder, not a game interface or capability assertion."""

    @staticmethod
    def capabilities():
        return {"mode": "native", "available": False, "atomic_completion": False,
                "documented_interface": None, "native_verified": False}

    def complete(self, *args, **kwargs):
        return {"status": "refused", "reason": "no_verified_native_interface", "native_verified": False}


class AtomicStash:
    """Bounded SQLite-only adapter, atomically verifying registered completions.

    Caller snapshots are simulation facts, never trustworthy native evidence.
    The ledger is append-only within its scope: receipts are never evicted.
    """

    def __init__(self, scope: str, bags=(), path: Path | None = None, *, reopen=False, max_records=MAX_RECORDS):
        self.scope = identifier(scope, "inventory scope")
        self.max_records = integer(max_records, "ledger capacity", minimum=1, maximum=MAX_RECORDS)
        self._lock = RLock()
        if not isinstance(bags, (list, tuple)) or len(bags) > 64 or any(not isinstance(b, Bag) for b in bags):
            raise ValueError("at most 64 validated bags are allowed")
        if len({b.id for b in bags}) != len(bags):
            raise ValueError("duplicate bag id")
        if reopen and bags:
            raise ValueError("reopening never reseeds inventory")
        if path is not None:
            path = Path(path)
            if path.suffix != ".sqlite3" or path.is_symlink():
                raise ValueError("a standalone ledger must be a nonsymlink .sqlite3 file")
            if reopen:
                if not path.is_file() or path.stat().st_size > 8 * 1024 * 1024:
                    raise ValueError("missing or oversized standalone ledger")
                # Reject foreign/corrupt input through a read-only connection first.
                self.db = sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True, isolation_level=None)
                self.db.row_factory = sqlite3.Row
                self.db.execute("PRAGMA foreign_keys=ON")
                self.db.execute("PRAGMA trusted_schema=OFF")
                try:
                    self._validate()
                    self._validate_scope()
                finally:
                    self.db.close()
            else:
                descriptor = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
                os.close(descriptor)
            address = path.resolve().as_uri() + "?mode=rw"
        elif reopen:
            raise ValueError("reopen requires a persistent standalone ledger")
        else:
            address = ":memory:"
        self.db = sqlite3.connect(address, uri=path is not None, isolation_level=None, timeout=1, check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA foreign_keys=ON")
        self.db.execute("PRAGMA trusted_schema=OFF")
        try:
            if reopen:
                self._validate()
                self._validate_scope()
            else:
                self.db.execute("BEGIN IMMEDIATE")
                for sql in SCHEMA.values():
                    self.db.execute(sql)
                self.db.execute("PRAGMA user_version=1")
                self.db.execute("PRAGMA application_id=1280069975")
                self.db.execute("INSERT INTO authorizations VALUES(?,?,'cancelled',NULL)", ("scope_anchor", canonical({"scope": scope})))
                for bag in bags:
                    self.db.execute("INSERT INTO bags VALUES(?,?,?,?,0)", (bag.id, bag.owner, bag.kind, bag.capacity))
                    for item, quantity in bag.items.items():
                        self.db.execute("INSERT INTO items VALUES(?,?,?)", (bag.id, item, quantity))
                self.db.execute("COMMIT")
                self._validate()
        except Exception:
            if self.db.in_transaction:
                self.db.execute("ROLLBACK")
            self.db.close()
            raise

    @staticmethod
    def capabilities():
        return {"mode": "standalone", "available": True, "atomic_completion": True,
                "documented_interface": "original_simulation_contract_v1", "native_verified": False}

    def close(self):
        self.db.close()

    def _validate_scope(self):
        stored_scope = self.db.execute("PRAGMA application_id").fetchone()[0]
        anchor = self.db.execute("SELECT payload FROM authorizations WHERE id='scope_anchor'").fetchone()
        if stored_scope != 1280069975 or anchor is None or json.loads(anchor[0]) != {"scope": self.scope}:
            raise ValueError("standalone ledger scope mismatch")

    def _validate(self):
        if self.db.execute("PRAGMA user_version").fetchone()[0] != 1:
            raise ValueError("unsupported standalone ledger schema")
        definitions = {}
        for row in self.db.execute("SELECT type,name,sql FROM sqlite_master"):
            if row["type"] == "index" and row["sql"] is None:
                continue
            if row["type"] != "table" or row["name"] not in SCHEMA:
                raise ValueError("unexpected ledger schema, view or trigger")
            definitions[row["name"]] = row["sql"]
        if definitions != SCHEMA:
            raise ValueError("standalone ledger schema differs from the supported contract")
        if self.db.execute("PRAGMA quick_check").fetchone()[0] != "ok" or self.db.execute("PRAGMA foreign_key_check").fetchone():
            raise ValueError("standalone ledger integrity failure")
        for table, ceiling in (("bags", 64), ("items", 192), ("authorizations", MAX_RECORDS + 1), ("operations", MAX_RECORDS), ("claims", MAX_RECORDS)):
            if self.db.execute(f"SELECT count(*) FROM {table}").fetchone()[0] > ceiling:
                raise ValueError("standalone ledger capacity exceeded")
        for bag in self.snapshot()["bags"].values():
            Bag(bag["id"], bag["owner"], bag["kind"], bag["capacity"], bag["items"])
            integer(bag["revision"], "stored revision", maximum=10**9)
        for claim in self.snapshot()["claims"].values():
            identifier(claim["origin"], "claim origin")
            choice(claim["item"], ITEMS, "claim item")
            integer(claim["remaining"], "claim quantity", maximum=1000000)

    def snapshot(self):
        with self._lock:
            bags = {}
            for row in self.db.execute("SELECT * FROM bags ORDER BY id"):
                contents = {r["item"]: r["qty"] for r in self.db.execute("SELECT item,qty FROM items WHERE bag=? ORDER BY item", (row["id"],))}
                bags[row["id"]] = {**dict(row), "items": contents}
            totals = {item: sum(b["items"].get(item, 0) for b in bags.values()) for item in ITEMS}
            claims = {r["origin"]: dict(r) for r in self.db.execute("SELECT * FROM claims ORDER BY origin")}
            return {"scope": self.scope, "bags": bags, "totals": totals, "claims": claims,
                    "operations": self.db.execute("SELECT count(*) FROM operations").fetchone()[0]}

    def plan(self, operation_id, encounter_id, moves, outcome="exchange", recovery_of=None):
        snapshot = self.snapshot()["bags"]
        involved = {bag for move in moves for bag in (move.source, move.destination)}
        if not involved <= set(snapshot):
            raise ValueError("an existing source and destination bag are required")
        return Plan(operation_id, encounter_id, self.scope, tuple(moves), {bag: snapshot[bag]["revision"] for bag in involved}, outcome, recovery_of)

    def register(self, plan: Plan, scene: Scene, participants, due_ms, expires_ms):
        if plan.scope != self.scope or not scene.safe or scene.save_slot != self.scope:
            raise ValueError("standalone inventory capability or scope unavailable")
        if plan.encounter_id == "scope_anchor":
            raise ValueError("reserved encounter id")
        refs = tuple(sorted(reference(r) for r in participants))
        if not 2 <= len(refs) <= 4 or len(set(refs)) != len(refs):
            raise ValueError("completion needs 2..4 distinct participants")
        integer(due_ms, "completion due")
        integer(expires_ms, "completion expiry", minimum=due_ms + 1)
        payload = canonical({"plan": plan.to_dict(), "session": scene.session_id, "participants": refs,
                             "due_ms": due_ms, "expires_ms": expires_ms})
        with self._lock:
            self.db.execute("BEGIN IMMEDIATE")
            try:
                previous = self.db.execute("SELECT payload FROM authorizations WHERE id=?", (plan.encounter_id,)).fetchone()
                if previous:
                    if previous[0] != payload:
                        raise ValueError("conflicting encounter authorization")
                else:
                    if self.db.execute("SELECT count(*) FROM authorizations").fetchone()[0] >= self.max_records + 1:
                        raise ValueError("completion journal full; receipts are never evicted")
                    self.db.execute("INSERT INTO authorizations VALUES(?,?,'active',NULL)", (plan.encounter_id, payload))
                self.db.execute("COMMIT")
            except Exception:
                self.db.execute("ROLLBACK")
                raise

    def cancel(self, encounter_id):
        with self._lock:
            self.db.execute("UPDATE authorizations SET state='cancelled' WHERE id=? AND state='active'", (encounter_id,))

    def complete(self, plan: Plan, scene: Scene, actors, at_ms):
        """Verify and commit in one SQL transaction; every failure rolls back."""
        integer(at_ms, "completion time")
        if not isinstance(plan, Plan) or not isinstance(scene, Scene) or not scene.safe or scene.save_slot != self.scope or plan.scope != self.scope:
            return {"status": "refused", "reason": "standalone_capability_or_scope", "native_verified": False}
        if not isinstance(actors, (list, tuple)) or len(actors) > 64 or any(not isinstance(a, Actor) for a in actors):
            raise ValueError("completion needs a bounded validated actor snapshot")
        current = {a.ref: a for a in actors}
        if len({a.ref.rsplit('@', 1)[0] for a in actors}) != len(actors):
            raise ValueError("duplicate completion actor handle")
        fingerprint = canonical(plan.to_dict())
        with self._lock:
            self.db.execute("BEGIN IMMEDIATE")
            try:
                existing = self.db.execute("SELECT * FROM operations WHERE id=?", (plan.operation_id,)).fetchone()
                if existing:
                    if existing["fingerprint"] != fingerprint:
                        raise ValueError("conflicting operation id")
                    receipt = {**json.loads(existing["receipt"]), "duplicate": True}
                    self.db.execute("COMMIT")
                    return receipt
                authorization = self.db.execute("SELECT * FROM authorizations WHERE id=?", (plan.encounter_id,)).fetchone()
                if not authorization or authorization["state"] != "active":
                    raise ValueError("completion is absent, cancelled or already consumed")
                proof = json.loads(authorization["payload"])
                if proof["plan"] != plan.to_dict() or proof["session"] != scene.session_id:
                    raise ValueError("completion authorization mismatch")
                if not proof["due_ms"] <= at_ms < proof["expires_ms"]:
                    raise ValueError("completion is early or expired")
                participants = [current.get(ref) for ref in proof["participants"]]
                if any(a is None or not a.eligible or not a.available for a in participants):
                    raise ValueError("missing, protected or reused completion participant")
                if any((a.x_mm-b.x_mm)**2 + (a.y_mm-b.y_mm)**2 > 6000**2 for a, b in combinations(participants, 2)):
                    raise ValueError("completion participants left the local scene")
                if self.db.execute("SELECT count(*) FROM operations").fetchone()[0] >= self.max_records:
                    raise ValueError("operation journal full")
                before = self.snapshot()
                bags = before["bags"]
                changes = {}
                for bag_id, revision in plan.revisions.items():
                    bag = bags.get(bag_id)
                    if not bag or bag["revision"] != revision or bag["owner"] not in proof["participants"]:
                        raise ValueError("missing bag, stale revision or wrong bag owner")
                for move in plan.moves:
                    changes[(move.source, move.item)] = changes.get((move.source, move.item), 0) - move.quantity
                    changes[(move.destination, move.item)] = changes.get((move.destination, move.item), 0) + move.quantity
                quantities = {(bag, item): bags[bag]["items"].get(item, 0) + delta for (bag, item), delta in changes.items()}
                if any(q < 0 or q > 1000000 for q in quantities.values()):
                    raise ValueError("insufficient existing inventory")
                for bag_id in plan.revisions:
                    total = sum(quantities.get((bag_id, item), bags[bag_id]["items"].get(item, 0)) for item in ITEMS)
                    if total > bags[bag_id]["capacity"]:
                        raise ValueError("destination capacity exceeded")
                claim = None
                if plan.recovery_of:
                    claim = before["claims"].get(plan.recovery_of)
                    move = plan.moves[0]
                    if not claim or claim["remaining"] != move.quantity or claim["custodian_bag"] != move.source or claim["item"] != move.item:
                        raise ValueError("missing or already consumed property claim")
                    if plan.outcome == "restitution" and move.destination != claim["victim_bag"]:
                        raise ValueError("restitution must return to the original victim bag")
                    if plan.outcome == "secondary_loss" and (bags[move.destination]["kind"] != "stash" or current[bags[move.destination]["owner"]].role != "player"):
                        raise ValueError("secondary loss requires an existing player stash")
                if plan.outcome == "return_property":
                    move = plan.moves[0]
                    if bags[move.source]["kind"] != "lost_property" or bags[move.destination]["kind"] != "pocket" or bags[move.source]["owner"] != bags[move.destination]["owner"]:
                        raise ValueError("lost property must return to its existing owner's pocket")
                for (bag_id, item), quantity in quantities.items():
                    if quantity:
                        self.db.execute("INSERT INTO items VALUES(?,?,?) ON CONFLICT(bag,item) DO UPDATE SET qty=excluded.qty", (bag_id, item, quantity))
                    else:
                        self.db.execute("DELETE FROM items WHERE bag=? AND item=?", (bag_id, item))
                for bag_id in plan.revisions:
                    self.db.execute("UPDATE bags SET revision=revision+1 WHERE id=?", (bag_id,))
                if plan.outcome == "loss":
                    move = plan.moves[0]
                    self.db.execute("INSERT INTO claims VALUES(?,?,?,?,?)", (plan.encounter_id, move.source, move.destination, move.item, move.quantity))
                elif claim:
                    move = plan.moves[0]
                    self.db.execute("UPDATE claims SET custodian_bag=?,remaining=? WHERE origin=?",
                                    (move.destination, 0 if plan.outcome == "restitution" else move.quantity, plan.recovery_of))
                after = self.snapshot()
                if before["totals"] != after["totals"]:
                    raise ValueError("conservation invariant failed")
                receipt = {"status": "committed", "duplicate": False, "operation_id": plan.operation_id,
                           "encounter_id": plan.encounter_id, "outcome": plan.outcome, "moves": [m.to_dict() for m in plan.moves],
                           "revisions": {b: after["bags"][b]["revision"] for b in plan.revisions},
                           "totals": after["totals"], "native_verified": False, "reward_minted": False}
                self.db.execute("INSERT INTO operations VALUES(?,?,?)", (plan.operation_id, fingerprint, canonical(receipt)))
                self.db.execute("UPDATE authorizations SET state='completed',operation=? WHERE id=?", (plan.operation_id, plan.encounter_id))
                self.db.execute("COMMIT")
                return receipt
            except ValueError as error:
                self.db.execute("ROLLBACK")
                return {"status": "refused", "reason": str(error), "native_verified": False}
            except Exception:
                self.db.execute("ROLLBACK")
                raise
