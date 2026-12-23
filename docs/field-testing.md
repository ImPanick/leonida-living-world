# Field cards and comparison

Generate a fresh card before a controlled test:

```sh
python3 -m leonida_living_world field-card --case greetings --output greeting-card.json
```

Available cases: `greetings`, `sidewalk`, `collision`, `witnesses`, `protection`,
`ambient`, `robbery`, `stash`, `burglary`, `rarity`, `native-encounters`.
Each card starts `NOT_RUN` with null observations and measurement values. The
release contains no actual native baseline. Do not replace an unknown value with
a prediction from the simulator.

Record build/platform, legitimate adapter version, tester/date, mod list,
pseudonymous save/profile token, location, density, time/weather, visibility,
actor generations, police position and mission/cutscene/menu/online flags. Log
the exact input timestamps, outcomes, response latency, police targets, owned
resources before/after, cleanup, CPU/memory distribution and recording reference.
Use PASS, FAIL, INCONCLUSIVE or NOT_RUN with deviations and safety skips.

| Case | Repeatable setup and acceptance |
| --- | --- |
| F01 greetings | Same neutral ambient actor; greet at 0, 1, 5, 10, 15, 20, 25, 30 seconds. Record acknowledgment, variety, cooldown/decline. Harmless inputs must not fabricate crime or aggression. |
| F02 sidewalk | Standing and an obstruction lasting 1, 4, 8 seconds, with/without a safe detour. Record wait/request/detour and no invented crime. |
| F03 collision | Rear contact, parked contact, yield failure, shared breach and incomplete evidence. Record geometry/evidence before attribution, then swap NPC/player roles. |
| F04 witnesses | Direct sight, hearing only, occlusion, no witnesses, duplicate events, reporter loss and generation reuse. Record what each witness could perceive; one finite local response at most. |
| F05 protection | Interrupt with protected actors, mission/menu/cutscene, slot/load, time jump, disappearance and unknown/online mode. Record skipped work, resource cleanup and save/quest integrity separately. |
| F06 ambient | Paired fictional district/context runs with recorded seed, density/time/weather, intentions, concurrency and cooldown; distinct quiet-area distributions. |
| F07 robbery choices | Ignore, voluntary help, secondary robbery and restitution; record each offender/witness/police attribution and prohibit forced combat or minted help rewards. |
| F09 burglary | Ignore/help/intercept with finite isolated props; verify player/mission bags unchanged, cancellation cleanup and once-only synthetic award. |
| F10 rarity | Large fixed-seed district distributions, affluent crime lower but nonzero, density off, visibility and cooldown/budget gates; no constant scenes. |
| F11 native encounters | Record an actual social-scene onset; observe at0/2/4/6s, compare End/context help at0.25s with Home dismissal and no input. Hold calibrated area/time/rain/actors constant, counterbalance trials, and record requests, real task acceptance/timing and unsafe transitions separately. No law/reward proof is implied. |
| F08 stash | Existing-bag transfer through stale/full/missing/protected/cancel/retry/reopen cases; total conservation and single completion consumption. Native behavior remains NOT_RUN. |

Compare at least three fresh baseline/candidate pairs, counterbalance order, and
hold positions, starting state, timing and visibility constant. Reset between
trials and document deviations. Stop a native trial if ownership, mission status
or supported capability is uncertain. The cards do not grant a native execution
capability.

The concrete automated control is `examples/harmless_repetition.json`: eight
greetings, three standing observations and four obstruction events. Its passive
reference has all modules off and produces zero effects. The explicit demo
candidate expects seven dialogue responses (three declines), four nonviolent
sidewalk responses, zero witness reports, zero police responses and zero
aggressive effects. `compare --check` verifies these manually specified synthetic
expectations through the real CLI. These numbers are **not** vanilla GTA VI
measurements. An actual native baseline remains a separate, unfilled field card.
