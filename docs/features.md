# Current feature support

All behavior below is standalone synthetic simulation. No native runtime claim
is made, and no Rockstar asset or proprietary code is bundled.

| Feature | Implemented behavior | Limit |
| --- | --- | --- |
| Social | Varied original greetings, directions, refusal, argument disengagement | Caller-supplied context, no voice/animation |
| Pedestrians | Space requests, wait/detour proposals, yield/pause/shelter scenes | No navigation executor or game geometry |
| Traffic | Evidence-based collision responsibility, driver yield/courtesy/breakdown scenes | Supplied driver roles/facts, no vehicle spawning |
| Districts | Four distinct authored profiles, supplied weights, revision updates, density/time/weather | Fictional schematic locations only, <=16 profiles |
| Independent NPC life | Per-actor goal stream, need, mood, readiness, reservations and cooldown | <=64 actors; session-scoped local state |
| Crime | Abstract NPC fictional exchanges, theft, muggings and separate robberies | Opt-in authored gang areas; no crime tactics/forced combat |
| Player choice | Ignore, voluntary help/restitution, explicit dealer mugging, secondary robbery | Existing local participants only; player never selected automatically |
| Witnesses | Sight/hearing distinction, delayed reporting, dedupe and generation guards | Synthetic 2D perception; no native identity proof |
| Police | Fair NPC/player attribution, one finite existing local response per incident | No spawning, forced attacks, arrests or wanted-level changes |
| Victims/aftermath | Assistance/loss reports, concern, aid, apology, preserved evidence and mood | Inert proposals; no automatic combat |
| Inventory | Atomic conserved exchanges/loss/recovery into existing synthetic bags | No native stash/rewards; journal saturation fails closed |
| Recovery | Ownership claim follows secondary loss, once-only restitution | Whole fungible unit claims; no unique asset persistence |
| Protection | Quest/menu/cutscene/mode/slot/generation/profile checks and cancellation | Simulator checks only; native protection unverified |

The v1 manual fixtures and CLI remain available for narrow rule testing. The v2
world fixtures add bounded scheduling and atomic outcomes. Actual game baseline,
native API compatibility, task ownership/restoration, navigation, native stash
proof, save/quest integrity and real frame cost all remain unmeasured.
