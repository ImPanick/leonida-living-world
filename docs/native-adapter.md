# ViceHook adapter: developer contract

The original C++ adapter targets the public ViceHook **v0.16.0** SDK at commit
`b0992801087c635fb814ad86db1603e0095e791e`. Sources:
[main.h](https://github.com/0x000NULL/vicehook/blob/b0992801087c635fb814ad86db1603e0095e791e/sdk/inc/main.h),
[types.h](https://github.com/0x000NULL/vicehook/blob/b0992801087c635fb814ad86db1603e0095e791e/sdk/inc/types.h),
[natives.h](https://github.com/0x000NULL/vicehook/blob/b0992801087c635fb814ad86db1603e0095e791e/sdk/inc/natives.h),
[plugin guide](https://github.com/0x000NULL/vicehook/blob/b0992801087c635fb814ad86db1603e0095e791e/docs/PLUGINS.md).
No newer SDK interface is assumed. Game compatibility is unverified.

## Implemented gameplay requests

`DllMain` registers a script fiber. The script registers PageUp/PageDown input,
module-owned menu items, event listeners and an unload callback. The add-on
starts disabled on each load. Its enable setting does not persist. PageUp asks
the existing menu host to open Living World; PageDown requests one nearby
NPC greeting, subject to a five-second actor cooldown. Key-up, autorepeat,
Alt and Ctrl combinations do not trigger a greeting.

The native behavior is deliberately limited to a timed
`TASK_TURN_PED_TO_FACE_COORD` request, at most 1.5 seconds, plus independently
authored text through `hudSubtitle`. The text is a subtitle, not synthesized
speech or a game dialogue-tree edit. Three greetings give way to a polite decline
when repeatedly greeting the same actor in thirty seconds. Ambient pairs receive
brief social text with no fighting or reward. Density is Off/Rare/Occasional:
0/50/100 chances per 10,000 at each five-second opportunity, before eligibility
and thirty-second pair cooldowns. The rare default is an opportunity rate, not
a promise of an encounter at a particular interval. Automatic selection includes
only NPCs. There is no fixed attraction or mandatory player participation.

## Guards and bounds

| Boundary | Adapter behavior |
| --- | --- |
| SDK | Exact `getHookVersion()==0x001000`, required exports working, all nineteen required public natives found |
| Story | `gameStoryKnown` and successful `getFlowState`: running, ticking, not busy |
| Context | Foreground; no loading screen; faded in; known idle autosave; no menu, mission/save event, death, vehicle or detected combat |
| NPC | Existing human, nonplayer, nonmission, visible, stopped, speed <=0.2, not dead/in vehicle/fleeing/in a scenario/in detected combat/shooting |
| Locality | <=15 metres from current player; configurable policy radius defaults to 10 metres; NPC pair <=4 metres |
| Work | At most 128 enumerated handles; at most 16 inspected per 250 ms; at most 64 policy candidates/memory rows; one pair per opportunity |
| Identity | Entire opaque 16-byte entity reference, never an integer cast or invented stable id |
| Mutation | Re-read context and actor immediately before each facing task |
| Disable/unload | Stop new requests, clear owned subtitle on unload; issued timed tasks expire within 1.5 seconds without clearing other mods' tasks |
| State | No actor creation, deletion, file/save write, task-clear, police dispatch, wanted-level edit or item award |

The SDK documents story-flow ticking as paused during a mission on a known story
build. That is an upstream contract, not a runtime finding by this project.
There is no separate proven online-session detector here. Enable only in an
authorized offline story session. Unknown story/build/capability states refuse
requests. Missing bindings are never replaced with guessed calls or raw memory.

Combat guards use melee/shooting flags and explicit candidate/player combat pairs; no undocumented null-target meaning is assumed. They do not certify detection of every latent combat or task state. Runtime conflict acceptance remains outstanding.

Pool sampling may omit nearby actors; selection is limited to the current
bounded sample. It cannot prove a complete crime or witness snapshot. Two facing
requests are not transactional: if the second actor becomes unsafe after the
first request, the first timed request expires and the second is refused. A
successful void task call proves only that a request was issued.

## Capability boundary

| Feature | Native SDK adapter | Portable simulation |
| --- | --- | --- |
| Greetings / NPC social exchanges | Concrete timed facing + HUD requests | Deterministic social/ambient rules |
| District map, regional roles, weather scheduling | No verified supplied game map binding | Four original profiles and validated supplied data |
| Sidewalk/traffic responsibility | No task executor | Bounded rules and authored evidence |
| Deals, theft, mugging, robbery, burglary | Disabled | Abstract random episodes, witnesses, actor attribution |
| Police investigation, pursuit, arrest | No supported offense/outcome adapter established; disabled | Finite investigation proposals; no invented pursuit/arrest result |
| Existing player stash transfers | No documented atomic completion/transfer binding; refused | Existing synthetic bags, conserved SQLite transactions |
| Burglary rewards | Native rewards refused | Finite isolated encounter-owned props and once-only synthetic receipts |

The Python engine is a separate offline CLI. Its output never authorizes a native
reward or NPC crime action. `NativeUnavailable` and `NativeLootUnavailable`
refuse rewards. Separate remove/add-item calls would not satisfy the atomic
binding requirement. No adapter exports simulated completion as game proof.

## Verification and outstanding acceptance

Local checks compile a Windows x64 `.asi` against the verified external SDK and
exercise `DllMain`, script registration/loop, input/menu/events, SDK calls,
argument-cell layout, revalidation and unload through an original fake host.
Portable C++ policy fixtures cover unsafe contexts, protected actors, repeated
harmless greetings, cooldowns and bounded random pairs. These are **host fixtures**,
not a running game. PE inspection confirms architecture and ViceHook imports;
it does not confirm loader or native behavior.

An authorized runtime tester must still record: exact build and SDK, clean
baseline/candidate repeated greeting cards, initial mission/menu/save/loading
and generation transition behavior, subtitle ownership, task expiry, keyboard
conflicts, other-mod task interactions, native frame cost, and unchanged saves
and quest state. No playable-release, quest-safety, pursuit/arrest or native
stash-compatibility certification is made. See [field testing](field-testing.md).
