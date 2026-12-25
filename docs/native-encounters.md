# Native social encounters

This is the C++ add-on's staged social director, separate from the Python crime
simulation. It requests existing NPC facing/waiting tasks and presents original
subtitles. The subtitles are authored encounter narration; no voice recording,
base-game dialogue tree, emotion, navigation or physical crime outcome is claimed.
Build and host-fixture checks do not establish live game behavior.

The implementation below is retained behind the production offline-authorization
gate. The reviewed SDKs cannot prove offline story/session state, so production
builds issue no gameplay reads, tasks, new gameplay HUD or area-calibration reads.
Authored host fixtures supply simulated authorization to test these paths; a menu
toggle cannot grant it. See [adapter contract](native-adapter.md).

## Encounters and intervention

Automatic scenes choose two nearby idle NPCs, or three for a small group. Five
weighted kinds are a friendly exchange, a disagreement, a small group, an offer
of help, and a courtesy pause. Each advances through facing, brief waiting and
closure stages over roughly six seconds. The director sends at most three task
requests per phase and never assigns the player automatically. No NPC is spawned
or armed. A request returning from a void native is not task-completion proof.

During a nearby eligible disagreement/help/courtesy scene, an owned contextual
prompt offers calm help. Use that prompt (the SDK's context button) or **End**.
The player must be within six metres of every participant. The NPCs receive brief
facing requests toward the player and the authored exchange closes. Repeated
help cannot repeat a phase. This is a social gesture/narration branch, not a
native arrest, restitution, item award or guarantee that AI accepted a request.

**Home** dismisses the prompt; the NPC scene continues. Ignoring it also leaves
NPCs to their own scene. **PageDown** greets another eligible idle NPC; active
participants and their cooldown are respected. **PageUp** opens configuration.
Key-up, autorepeat, Alt and Ctrl combinations do not trigger actions.

## Area calibration and rarity

There are no guessed game districts or bundled map coordinates. Choose an **Area
social profile** and **Use my position as this area's center (60m)** in the menu.
This explicitly records a session-only circle around the current player position.
Up to sixteen circles are accepted; duplicate centres are refused. The nearest
containing centre wins overlaps. Nothing is written to a game/save/config file.
Reloading forgets the circles. Capture configures a region; it never forces a scene.

Unconfigured places use the quiet profile. The original profiles are social
mixtures, not assertions about game factions, demographics or native crime rates:

| Profile | Activity multiplier | Exchange / disagreement / group / help / courtesy weights |
| --- | ---: | --- |
| Quiet neighborhood | 60% | 60 / 4 / 12 / 18 / 6 |
| Busy market | 110% | 34 / 12 / 18 / 16 / 20 |
| Evening social | 90% | 38 / 12 / 30 / 12 / 8 |
| Transit area | 70% | 25 / 4 / 8 / 23 / 40 |

Rare density is a base 50 chances per 10,000 per five-second opportunity;
Occasional is 100 and Off is zero. A clear afternoon quiet profile therefore has
30/10,000 per opportunity before eligibility and cooldowns; market has 55/10,000.
At 22:00–05:59 ordinary profiles halve activity and reduce group weight; the
evening profile instead uses 140% of its activity and a group weight of 40.
Rain level >=0.2 reduces activity to 70%, halves group weight and adds 15 courtesy
weight. Invalid clock/rain/capability data disables this director. Basic greetings
have separate capability checks.

All NPCs have authored transient participation tendencies keyed to their entire
opaque reference. Those are simulation choices, not readings of native personality
or faction records. They influence who initiates an encounter. Only NPCs already
present and eligible can participate. No fixed attraction or guaranteed cadence
is created. Off stops new starts; turning the encounter module off also cancels
future phases of an active scene.

## Bounds, protection and cleanup

At most one active scene, three participants, sixteen calibrated areas, sixty-four
cooldown records, a thirty-second global cooldown, ninety-second area cooldown
and 120-second actor cooldown. New scenes need visible, idle, nonmission humans
2..15 metres from the player and <=4 metres from each other. Discovery reads at
most 128 handles and inspects sixteen per 250ms; up to three active participants
are refreshed directly so rotating discovery cannot orphan a scene. Immediately
before each task, live context and the whole reserved participant set are checked
again. A phase has at most three mutations; a simultaneous unrelated manual
greeting can add one. These are operation bounds, not measured native frame costs.

A scene cancels on missing/reused/protected/dead/speaking/ragdoll/injured/moving
participants, unsafe context, area departure, large time jump, unsupported
capabilities, disable or lifetime >8 seconds. Generation equality uses both cells
of the SDK entity reference. No player tasks, saves, inventory, wanted state,
voice assets or unrelated NPC tasks are edited. Menu/save/mission/disable/unload
remove only the owned prompt; unload also clears the owned subtitle. Future
commands stop. Task arguments request 1000ms standing or 1500ms facing, never
an indefinite duration. Actual task timing, cancellation and interaction with
other mods remain runtime acceptance requirements; full task restoration is not
provided. Partial task issue is not atomic: an earlier request cannot be rolled
back by clearing unrelated tasks when a later participant becomes unsafe.

## Law and reward boundary

NPC crime, fair offender dispatch, pursuit/arrest and atomic existing-stash
rewards remain unavailable in the native director. Reviewing the public 0.31 SDK
did not establish those contracts. `REPORT_CRIME(int)` has no documented NPC
suspect argument; the LAW dispatch/behavior signatures have underspecified flags
and identifiers. The newer `itemAwardGrant` grants player inventory/unlocks and
save state; it is not an atomic completion-bound transfer from isolated encounter
escrow into an existing stash. None of these calls is used. No actor is branded
criminal from a social role, and no player wanted substitute is applied.

The separate offline simulation retains district-specific fictional crime,
witness/police attribution, voluntary branches and protected original loot. Its
synthetic completion receipts never authorize a native award. Additional native
capabilities and authorized runtime field evidence are still required for that
part of the vision.
