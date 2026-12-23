# Leonida Living World

An offline CLI prototype for fictional NPC social life, districts, traffic,
witnesses, police responses and conserved simulated inventory. **Standalone
simulation only; this is not a playable mod and GTA VI compatibility is unproven.**

**Install/load:** clone or extract this source, open a terminal in its directory,
and use Python 3.11+ with SQLite support. No pip install or game loader is needed:

```sh
git clone https://github.com/ImPanick/leonida-living-world.git
cd leonida-living-world
python3 -m leonida_living_world world examples/world/robbery_secondary_and_return.json --config configs/world.toml --check
```

**Controls:** commands are `world` (ambient simulation), `run` (manual scenario),
`compare` (synthetic control comparison), and `field-card` (blank test record).
Use `--help`; `--config FILE` opts into modules and `--output NEW.json` saves a new
report. There are no in-game keys or controller bindings. All modules default off.

**Uninstall:** remove the extracted folder; keep any reports you want. If you used
the optional package install, run `python3 -m pip uninstall leonida-living-world`
in that environment. Game files are never installed or modified.

[Install details](docs/installation.md) · [User guide](docs/user-guide.md) ·
[World/choices](docs/ambient-world.md) · [Configuration](docs/configuration.md) ·
[Features/status](docs/features.md) · [Compatibility](docs/compatibility.md)

Original code/text/fixtures: [MIT](LICENSE). Rockstar retains ownership of its
assets, names and marks. No game assets, binaries, leaked or proprietary code are
included. Native gameplay and native rewards are unavailable.
