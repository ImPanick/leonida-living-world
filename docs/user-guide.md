# Offline CLI user guide

Use `run` to inspect candidate proposals or `compare --check` to verify the same
inputs against manually specified summary expectations. The reference has all
modules off and is a passive synthetic control. It contains no measurements from
an unmodified game.

```sh
python3 -m leonida_living_world run examples/collisions.json --config configs/demo.toml
python3 -m leonida_living_world compare examples/npc_crime.json --config configs/demo.toml --check --output npc-comparison.json
python3 -m leonida_living_world field-card --case sidewalk --output sidewalk-card.json
```

Exit code 0 means successful execution (and matching expectations when checked),
1 means a comparison mismatch, and 2 means invalid input, configuration or I/O.
An output file must be a new `.json` path; existing files are never replaced.
Reports are assembled before output, so invalid later frames cannot produce a
partial stdout report. `--help` documents each command's arguments.

The included fixtures cover repeated harmless actions, NPC crime with witnesses
and aftermath, low-speed collision responsibility, and protected/online scenes.
All fixture positions, actor IDs, events and text are original synthetic data.

## Scenario format

```json
{
  "schema_version": 1,
  "name": "hello",
  "context": {"session_id": "test", "save_slot": "synthetic-slot", "mode": "standalone"},
  "actors": [
    {"ref": "visitor@1", "role": "player", "x_mm": 0, "y_mm": 0},
    {"ref": "neighbor@1", "role": "npc", "x_mm": 1000, "y_mm": 0, "facing": "west"}
  ],
  "frames": [
    {"at_ms": 0, "event": {"id": "g1", "kind": "greeting", "actor": "visitor@1", "target": "neighbor@1"}}
  ]
}
```

IDs contain 1–64 ASCII letters, digits, `_` or `-`. Actor references use a handle
of at most 48 such characters and a generation `1..999999`, separated by `@`.
Only one generation of a handle may appear in a current snapshot. Coordinates
are integers in `-10000000..10000000`; facing is north/south/east/west. Roles are
`npc`, `player`, `police`. Actor flags `protected`, `ambient`, `can_report` and
`available` default to false, true, true and true respectively. `visible` defaults true and gates world encounters.

Every frame requires `at_ms` and an event. Optional `actors` and `context` replace
the **entire** snapshot for that frame; omitted values use the root defaults,
not the previous frame's override. Timestamps are nonnegative integers up to
10^12 and monotonic within a session. A new session/save slot permits a reset
clock and clears memory. Large gaps also clear memory.

Context accepts `mission_active`, `cutscene_active`, `menu_open`, all default
false. Only `mode: standalone` runs. `offline`, `online`, and `unknown` modes
block and clear work: these input labels do not execute the separate native social adapter.

## Events and details

Every event has a unique `id` and a `kind`. All except `advance` require an
`actor`; all except `advance` and `standing` also require a different `target`.
Participants and `occluded_from` references must exist in the current snapshot.

| Kind | Details (defaults unless marked required) |
| --- | --- |
| standing | None; harmless observation only |
| greeting | `tone`: neutral, friendly, rude; default neutral |
| dialogue | `intent`: small_talk, directions, decline; default small_talk |
| sidewalk_blocked | `blocked_for_ms`: 0; `detour_available`: false |
| collision | `contact`: unclear/rear_end/parked/crossing; `evidence_complete`: false; `actor_breach`, `target_breach`: false; `rear_actor`, `moving_actor`, `right_of_way`: actor/target/unknown, default unknown; `injury`: false; `impact_mm_s`: 0; `occluded_from`: [] |
| crime | **required** `offense`: assault/theft/vandalism/dangerous_driving; `injury`: false; `occluded_from`: [] |
| aftermath | `action`: apologize/help/repair_exchange/leave; default apologize |
| advance | No participants or details; service pending reports and lifetimes |

Collision, crime and aftermath require `incident_id`. Event IDs deduplicate
retries; incident IDs correlate independently observed copies of the same event.
Reusing an ID for conflicting facts preserves the original evidence and returns
a conflict reason. Use separate incident IDs for genuinely separate events.
Deduplication is guaranteed only within configured retained memory. Aftermath
must name the original two participants; apology additionally needs established
responsibility. `blocked_for_ms` and `impact_mm_s` are integers `0..600000`.

Unknown fields, duplicate JSON keys, nonfinite numbers, oversized files and
unsupported schema versions fail explicitly. Scenarios are limited to 1 MiB
and the configured maximum frames/actors. They cannot execute scripts.

## Reading reports

Each step includes inert `effects`, witness `observations`, reason codes, live
`state_counts`, and bounded-operation `work` counters. `handled` means effects
were emitted; `ignored` means none were emitted, though observations can still
be retained. `blocked` means a protection gate cleared the session; `limited`
means a resource cap refused some work. `duplicate`/`rejected` identify replay or
conflicting event IDs. Report servicing can accompany an otherwise ignored
event, so read effects and reasons together.

An effect's `actor` is its proposed responder and `target` its recipient when
present. A collision assessment uses the initiating event actor and target;
fault is in `data.responsible`, not implied by this ordering. Participant
aftermath effects are acknowledgments by the other participant. A witness report
stores the perceived suspect in testimony data, not as a witness task target.
A location-only police response has a null target. No effect moves an actor,
plays dialogue, damages anything, raises wanted levels or modifies a game.

In Python, use `Engine(Config(...)).step(scene, complete_actor_snapshot, event,
at_ms)` with the exported validated types. The engine has no I/O. Reset it on
caller unload with `engine.reset()`. It has no serialization of persistent NPC
memory and cannot load a native save file.
