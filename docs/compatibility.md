# Compatibility and protection

| Environment | Support in this release |
| --- | --- |
| Standalone Python scenario/CLI | Implemented, Python 3.11+ required |
| Linux with Python 3.12 | Development/test environment |
| Windows/macOS or other Python versions | Portable standard-library design; not runtime-certified here |
| Native GTA VI, any build/platform | No adapter, loader, entry point or compatibility claim |
| Online play | Unsupported; context blocks all work |
| Other mods | No integration or conflict certification; independently namespaced package |
| Standalone fictional inventory | Atomic SQLite simulation, existing synthetic bags only |
| Native stash/reward operation | Unavailable; no documented supported interface supplied |

There is no game discovery, injection, binary patching, native identifier table,
proprietary interface, external runner, DRM/anti-cheat operation, or game asset.
The simulator cannot change game actors, native tasks, missions, police or saves.
All effect outputs are inert data. Successfully running a mock or portable case
provides no evidence of native correctness.

Only `standalone` context is accepted. Mission, cutscene, menu, offline/native,
online or unknown contexts clear local memory and emit no effects. Events with
protected or nonambient participants also block and clear pending work. Protected
witnesses/officers are excluded; missing/reused generations cannot acquire old
proposals. A session/slot change clears memory. A gap greater than the configured
time-jump threshold discards backlog. There are no native save writes, persistent
NPC records or background tasks to restore after process exit.

These are simulator safeguards. Actual game save/quest protection, actor
ownership, cancellation/restoration and mode detection remain unverified because
no legitimate native adapter or runtime is included. Any adapter would need its
own documented capability and target-build evidence before its outputs could be
executed. An `offline` label by itself grants no native capability.

Original Python, fixture facts, dialogue and schematic geometry are MIT licensed.
No third-party data/media is bundled. Package build tools are separate from
runtime dependencies. User-supplied scenarios are local JSON and must not contain
assets or code they lack permission to redistribute.

Rockstar retains ownership of its assets. All district labels, categories,
dialogue, tokens and coordinates here are independently authored schematic
fiction. No native map, location/faction identifier, inventory item identifier or
game asset is implied by a simulation label. A simulated completed encounter is
not a native completion receipt and cannot authorize a real game reward.

`NativeUnavailable` always refuses. A future bridge must prove a documented,
legitimate interface that can atomically verify completion and transfer existing
items into the verified existing player's stash. An interface offering only
separate non-atomic remove/add calls is insufficient. Unknown capabilities remain
disabled; there is no fallback to game-file edits or guessed calls.
