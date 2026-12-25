# Compatibility

| Surface | Verified state |
| --- | --- |
| Python CLI | Deterministic offline tests and isolated package lifecycle on Linux Python 3.12 |
| Other Python platforms/versions | Python >=3.11 design; CI configured for Linux 3.11/3.12/3.13, remote execution not assumed |
| ViceHook adapter | Original x64 ASI cross-build against exact public SDKs 0.16.0 and 0.31.0; actual entry-point host fixtures |
| Game runtime / loader / NPC behavior | Not executed or verified here |
| Native crime / police pursuit / arrest | Missing a verified supported gameplay/outcome adapter; disabled |
| Native stash / burglary rewards | Atomic completion/transfer binding unavailable; refused |
| Online/unknown/transitioning mode | Gameplay denied; reviewed SDKs lack authoritative offline/session proof, so production gameplay remains gated |
| Other mods | No runtime conflict certification; actor/task safety must be field-tested |

The add-on's current gameplay requests are greetings and rare staged NPC social scenes, optional area calibration, time/rain weighting and voluntary help/ignore branches. See [native adapter](native-adapter.md) for exact SDK calls,
bounds, guards and pending field acceptance. Compilation and fake host success
are not evidence that an actual game will load or execute it correctly. Other SDK versions are refused until separately reviewed and tested.
The implementation is retained behind the offline authorization boundary. PageUp
can open local menus; no checkbox grants missing runtime proof. Gameplay reads,
NPC tasks, new gameplay HUD and calibration remain denied in production until a
documented authoritative provider is available. The Python simulation is usable
independently. See the permanent [release policy](RELEASE_POLICY.md).

The separate Python simulation accepts only `standalone` context. Protected,
mission/cutscene/menu, unknown/native/online modes, stale generations and session
transitions cancel pending work. These are offline rule safeguards, not native
save or quest certification. No Python output is executed in the game.

Districts, roles, dialogue, coordinates, props and tokens are original schematic
fiction. They do not name native map areas, faction or inventory identifiers.
Burglary uses only an isolated finite synthetic prop pool; player stash and
mission loot are never its sources. Native rewards fail closed. A future bridge
requires atomic completion validation and a verified existing stash, not guessed
item identifiers, separate debit/credit calls or a caller-asserted completion.

Original code is MIT. Rockstar Games/Take-Two retain all rights in their assets
and marks. No game assets, binaries or proprietary/leaked code are copied into
this source. The external public SDK has its own [notices](../NOTICE.md).
No game-file extraction, binary patch, runner deployment, DRM or anti-cheat
operation is part of the project.
