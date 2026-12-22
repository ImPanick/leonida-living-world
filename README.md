# Leonida Living World

A portable, deterministic simulation of small social, pedestrian, collision,
witness and police-response scenes. **This is standalone research software. It
does not change GTA VI, install in a game, or establish native compatibility.**

The engine turns caller-supplied facts into inert, explainable proposals. It
handles greeting variety and refusal, blocked sidewalks, evidence-based collision
responsibility, local aftermath, witness reports, and finite police attention to
NPC or player offenses under the same rules. Harmless repetition creates no crime.

Version 0.2 adds revisioned fictional districts, seeded ambient scheduling,
independent NPC goals, eleven non-crime scene types, and abstract fictional deals,
theft, muggings and robberies. Players can ignore a robbery, voluntarily help its
victim, or commit a separate secondary robbery. Existing fictional items move
through an atomic standalone stash adapter; restitution preserves ownership and
retries cannot award them twice. No rewards are minted and no combat is forced.

Run from an extracted source tree with Python 3.11 or newer:

```sh
python3 -m leonida_living_world compare examples/harmless_repetition.json --config configs/demo.toml --check
python3 -m leonida_living_world run examples/npc_crime.json --config configs/demo.toml
python3 -m leonida_living_world field-card --case greetings
python3 -m leonida_living_world world examples/world/robbery_secondary_and_return.json --config configs/world.toml --check
python3 -m unittest discover -s tests -v
```

The comparison uses a **passive synthetic harness reference**, with modules off,
and the same inputs with modules on. It is not an observed unmodified-game
baseline. Field cards start `NOT_RUN`; real observations must be recorded
separately. Every simulation report marks `native_verified: false`.

All modules default off. `configs/demo.toml` enables the six original rule
modules; `configs/world.toml` explicitly enables the expanded world simulation.
Reports print to stdout; `--output new-report.json` creates a new file and refuses
to overwrite an existing path. No installation in a game directory is needed.

| Read next | Purpose |
| --- | --- |
| [Installation](docs/installation.md) | Running, optional package install, update and uninstall |
| [User guide](docs/user-guide.md) | Fixtures, CLI, scenarios and report interpretation |
| [Configuration](docs/configuration.md) | Independent switches, timings and hard ceilings |
| [Rules](docs/rules.md) | Deterministic decisions, uncertainty and local memory |
| [Compatibility](docs/compatibility.md) | Supported execution scope and protection boundaries |
| [Field testing](docs/field-testing.md) | Controlled baseline cards and repeatable actions |
| [Contributing](docs/contributing.md) | Checks, source export and privacy guard setup |
| [Ambient world](docs/ambient-world.md) | Fictional profiles, actor intentions and world scenarios |
| [Transactions](docs/transactions.md) | Conserved items, completion gates, retries and restitution |
| [Feature support](docs/features.md) | Current behavior and execution boundaries |

Original MIT code, dialogue and synthetic fixtures. No game assets, external
runtime packages, game runner, native identifiers or save-file access. This
project operates independently of other mods.

Rockstar retains full ownership of its assets, names and marks. No Rockstar
assets, leaked code or proprietary internals are copied or bundled. MIT covers
only this project's independently authored code, text and synthetic fixtures.
