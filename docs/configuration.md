# Configuration

Pass `--config path/to/settings.toml` to `run` or `compare`. Omitting it leaves
every module off. Unknown settings, booleans represented as numbers, invalid
dependencies, and values outside bounds are errors. Configuration is read once
per run and is limited to 64 KiB. There is no remote configuration.

```toml
[features]
social = true
sidewalks = true
traffic = true
aftermath = true
witnesses = true
police = true
```

| Switch | Enabled behavior | Requirement |
| --- | --- | --- |
| social | Greeting/dialogue responses, cooldown, recent context | None |
| sidewalks | Wait, ask for space, supplied safe detour | None |
| traffic | Collision responsibility and nonviolent safety/exchange | None |
| aftermath | Bystander concern/aid and participant aftermath actions | An existing traffic or crime incident for participant actions |
| witnesses | Sight/hearing observations and crime reports | None |
| police | One finite existing-officer response per reported crime | `witnesses = true` |
| ambient | Weighted world scheduler and encounter lifecycle | None |
| crime_events | Scheduler and player-requested abstract fictional crime scenes | `ambient = true`, `witnesses = true` |
| inventory | Conserved standalone SQLite item consequences | `ambient = true`; a simulation adapter |
| victim_behavior | Nonviolent request-assistance/report-loss proposals | A crime observed by the rule engine |

Features follow the explicit dependencies in the table. For example,
traffic works without witnesses, and witnesses can produce reports with police
off. Aftermath never changes whether evidence is retained. A collision is not
automatically classified as an offense.

Capacity settings can only reduce these default hard ceilings:

| `[limits]` setting | Default and maximum |
| --- | ---: |
| max_actors | 64 |
| max_events (frames per scenario) | 4096 |
| max_incidents | 64 |
| max_pairs | 128 |
| max_seen_events | 512 |
| max_witnesses (per incident) | 8 |
| max_effects (per step) | 16 |
| max_active_responses | 4 |

Every capacity must be an integer at least 1. Oversized snapshots block and clear
the session. Other exhausted memory budgets refuse new work with a reason code;
they do not evict history to make an interaction more aggressive. Even when
replay memory refuses new input, existing report/response lifetimes are serviced.
A witness cap
keeps the strongest/closest observations and reports `witness_budget`. Effect
capacity preserves report/dispatch state only for effects actually emitted.

| `[timing]` setting | Default, milliseconds |
| --- | ---: |
| social_cooldown_ms | 5000 |
| pair_window_ms | 30000 |
| memory_ttl_ms | 120000 |
| report_delay_ms | 1500 |
| report_expiry_ms | 15000 |
| response_duration_ms | 4000 |
| officer_cooldown_ms | 10000 |
| time_jump_ms | 30000 |

Each timing is an integer from 1 through 600000. Report delay must precede report
expiry; memory TTL must exceed expiry plus response duration, and the social
window must fit within TTL. Officer cooldown starts when the response completes.
A gap strictly greater than `time_jump_ms` clears old work rather than simulating
missed frames. Configure this threshold deliberately for sparse scenarios.

Positions are integer millimetres and timestamps integer milliseconds. Geometric
and responsibility policy constants are described in [Rules](rules.md), rather
than exposed as arbitrary aggression settings.

## Ambient world limits

`configs/world.toml` opts into all current modules. Additional `[world]` settings:

| Setting | Default | Limit |
| --- | ---: | --- |
| max_active | 8 | 1..8 total encounters |
| max_per_district | 4 | 1..4 encounters per district |
| max_history | 128 | 1..128 terminal encounters |
| max_seen_frames | 128 | 1..128 recent frame fingerprints |
| interval_ms | 5000 | 250..60000; one random opportunity per interval |
| replay_ttl_ms | 30000 | interval..120000 |
| actor_cooldown_ms | 15000 | interval..120000 |
| global_cooldown_ms | 10000 | 0..600000; random starts only |
| district_cooldown_ms | 45000 | 0..600000; per-area random starts |
| crime_cooldown_ms | 120000 | 0..600000; per-area random crime |
| event_window_ms | 60000 | interval..600000 |
| max_starts_per_window | 3 | 1..16 random starts in window |
| min_distance_mm | 0 | Nonnegative exclusion radius |
| max_distance_mm | 60000 | Greater than min, <=100000 |

An actor belongs to at most one active encounter. Pending completions and police
timers continue under input backpressure. Explicit voluntary branch requests can
continue their original episode through cooldown, but cannot reserve a busy
participant twice. Feed world snapshots at 250 ms or slower; this is a bounded
scene scheduler, not a per-render-frame hook. Large elapsed gaps cancel backlog.
The standalone transaction ledger retains at most 512 authorizations/operations
and never evicts receipts to accept a new award. Native rewards have no enabling
configuration switch. The original explicit v1 `crime` input remains governed by
`witnesses`; `crime_events` gates generated and requested world scenes.

## Encounter props and native controls

`encounter_loot` defaults false, requires `crime_events`, and enables only the
isolated synthetic burglary prop pool. It cannot authorize native awards or
change existing player/mission bags. Set `ambient = false` with its dependent
features off to disable scheduling; set environment density zero to stop random
starts while existing scenes resolve. Set `crime_events` and `encounter_loot`
false together to disable generated crime.

These TOML settings configure the Python CLI only. The native add-on uses its
PageUp menu: per-load enable (off initially), ambient/social and greeting toggles,
density Off/Rare/Occasional, plus optional session-only calibrated area profiles. There is no native crime/reward enabling switch. The staged director uses fixed safety bounds and live clock/rain reads; see [native encounters](native-encounters.md).
See [native adapter](native-adapter.md) for exact constants and safety gates.
