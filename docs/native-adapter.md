# Native adapter: developer contract

The original C++ adapter supports the reviewed public SDK surfaces of
ViceHook **0.16.0** (source `b0992801087c635fb814ad86db1603e0095e791e`) and
**0.31.0** (source `60c0211c291f393e3c40af2499aa32ddd30b3dd2`). Other versions are
refused. Both external SDKs are individually hash-pinned and compile/fixture
tested. Entity/Vector3 and native-caller header bytes are identical between the
two pins. This does not certify either version in an actual game.

Public contracts:
[0.16 SDK](https://github.com/0x000NULL/vicehook/tree/b0992801087c635fb814ad86db1603e0095e791e/sdk/inc),
[0.31 SDK](https://github.com/0x000NULL/vicehook/tree/60c0211c291f393e3c40af2499aa32ddd30b3dd2/sdk/inc),
[plugin guide](https://github.com/0x000NULL/vicehook/blob/60c0211c291f393e3c40af2499aa32ddd30b3dd2/docs/PLUGINS.md).
No private memory, game-file extraction or undocumented identifier is used.

## Entry point and capability groups

**Offline authorization:** both reviewed SDKs lack a documented authoritative
offline/session/transition contract. `gameStoryKnown()` describes build support,
not the current mode; `getFlowState` is not an online exclusion proof. The
production adapter therefore makes no gameplay calls. It retains the full social
implementation below and local menus; an authored fixture-only provider exercises
the authorized paths. A menu toggle cannot satisfy this gate. No export or native
identifier is invented to fill the gap.

`DllMain` registers a script fiber. It registers module-owned menu items,
keyboard input, event listeners and an unload callback. Starts disabled; enable
only in an authorized offline story session. PageUp opens the menu; PageDown
greets a nearby idle NPC. End/context prompt offers help; Home dismisses it.
See [social encounters](native-encounters.md) for actual phases and controls.

Core capability checks require exact reviewed SDK version, working worldGetAll,
getFlowState, hudSubtitle and autosaveRunning, plus twenty-two required public
native wrappers. These include existing actor/context checks and new ragdoll,
fatally-injured and speech-state reads. The staged director separately requires
TASK_STAND_STILL, GET_CLOCK_HOURS and GET_RAIN_LEVEL with valid data. Missing
enhanced capabilities disable the director while guarded basic greetings can
remain available. A contextual prompt is shown only if its SDK exports work.

Generated native identifiers come only from external verified headers and remain
ignored build output. No SDK header or import library is included in public
source. `TASK_TURN_PED_TO_FACE_COORD` and `TASK_STAND_STILL` are the only NPC
mutation requests. Both use positive finite duration arguments. Subtitles contain
original text. No combat, model/animation identifier, task clear, spawn/delete,
scripted voice, native crime, wanted edit, navigation or reward operation exists.

## Protection contract

An authoritative host sample must explicitly report offline story mode with a
nonzero session identity. Every gameplay read checks a fresh sample before and
after the call, latching any loss or change; mutations recheck immediately before
issue. The native port also requires the same session as the current frame.
Unknown, online, transitioning, unavailable or changed sessions stop further
gameplay calls, disarm actions and cancel local pending work. Only owned HUD
resources are cleared, where the cleanup export remains supported. Production
builds cannot use the fixture provider.
Loss is latched even if the next host sample appears safe again. Resuming requires
a new explicit enable request and fresh valid host proof; a returned safe sample
alone cannot silently reactivate effects.

After that independent gate, known story flow must be readable, running, ticking and not busy; foreground,
loaded, faded-in, known idle autosave, no menu/mission/save event, death, player
vehicle or detected combat. Calibration is an explicitly requested read-only
configuration operation and may read position while the menu is open; it cannot
issue gameplay tasks through that exception.

NPCs must exist, be human, nonplayer, nonmission, visible, stopped and speed <=0.2,
not fleeing, in a vehicle/scenario, speaking, ragdoll, fatally injured, dead,
shooting or in detected combat. Combat guards use melee/shooting and explicit
candidate/player combat pairs, not undocumented null-target semantics. No native
police-role filter or guarantee of detecting every latent combat/task is claimed.
Actor identity always preserves the whole opaque 16-byte reference.

The SDK describes flow ticking as paused during a mission on a known build.
That is upstream documentation, not this project's observation. The missing
offline authorization contract keeps production gameplay gated, including
calibration reads. Mode/build/capability uncertainty fails closed. Existing NPC task ownership cannot be fully restored: only short
requests are sent and future requests stop on interruption. Actual expiry and
quest/save safety require runtime validation. No full task-clear fallback exists.

## Gameplay coverage and remaining bindings

Native greetings and staged NPC social scenes now have concrete task/HUD/input
paths with optional area calibration, time/rain weighting, cooldowns, voluntary
help/ignore branches and bounded active refresh. These are not passive UI pages.
The current scene types are original social exchanges, not native crimes.

Native district map/faction data, reliable offense/initiator observations,
suspect-specific witness/dispatch integration, lawful pursuit/arrest outcome
proof, and atomic completion-bound existing-stash transfers are not established.
The public 0.31 item/award and LAW surfaces do not satisfy those requirements.
Those operations remain disabled. The Python crime/loot engine stays separate;
its synthetic receipts cannot become native completion proof. See
[compatibility](compatibility.md) and [transactions](transactions.md).

## Evidence boundaries

Policy fixtures exercise rarity, weights, memory/budgets, stages, safe interruptions
and intervention. Actual DllMain/script/menu/input/event fixtures compile against
the external SDK and drive original fake results through its cell ABI. Both SDK
pins cross-build a Windows x64 ASI. Clean extract/package/history/privacy checks
are separate. None of these executes the ASI in GTA VI.

Authorized field acceptance remains: clean baseline/candidate pairs, actual
loader/menu/prompt/keys, NPC task acceptance/timing and voice/task conflicts,
mission/save/quest transitions, exact generation/area changes, native frame cost
and other-mod behavior. No playable-release certification or live reward/law
compatibility claim is made. [Field cards](field-testing.md) remain NOT_RUN until
an actual tester records observations.
