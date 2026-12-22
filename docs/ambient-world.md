# Ambient world

Run the expanded simulation through its real entry point:

```sh
python3 -m leonida_living_world world examples/world/dealer_stash.json --config configs/world.toml --check
python3 -m leonida_living_world world examples/world/quiet_life.json --config configs/world.toml
```

Every report says `standalone_synthetic` and `native_verified: false`. Encounters
and actor intentions are data, not tasks executing in a game. The world owns no
NPC, vehicle, weapon, item model, animation, map or game save.

## Profiles and variety

Four original fictional profiles ship: Meadow Arcade (community/pedestrian
activity), Lantern Quay (quiet traffic/help activity), Cinder Yard (mixed life
and fictional offenses, more active at night), and Rivet Market (daytime social
activity with a different fictional crime mixture). They are not game locations.
Supply 1..16 profiles, or omit `districts` to use these defaults. A profile has:

| Field | Meaning |
| --- | --- |
| id, revision, label | Internal fiction ID, increasing revision 1..1000000, printable label <=100 characters |
| gang_area | Explicit authored fictional scene flag; required for nonzero crime weights |
| activity | Base opportunity chance 0..10000 |
| weights | Category integer weights 0..1000; omitted categories have weight zero |
| time_percent | morning/afternoon/evening/night multipliers 0..1000%, default 100 |
| weather_percent | clear/rain/storm multipliers 0..1000%, default 100 |

The environment supplies district, density 0..100, time band and weather. Chance
is `min(10000, activity*density*time_percent*weather_percent/1000000)`, floored to
an integer. Night also increases crime category weights by 50% and reduces
greeting/gathering weights to 60%; rain/storm favors shelter/help/breakdowns,
reduces gatherings/deals to 25%, and other weights to 80%. These are explicit
fictional policy choices. Zero density, zero activity or no willing local pair
produces quiet. The scheduler never substitutes uniform random encounters.

Categories are `greeting`, `argument`, `gathering`, `lost_property`, `breakdown`,
`help`, `pedestrian_yield`, `pedestrian_pause`, `traffic_yield`,
`traffic_courtesy`, `shelter`, `fictional_deal`, `theft`, `mugging`, `robbery`.
Arguments end in disengagement without assault. Gatherings require three actors.
Traffic and breakdown initiators require a supplied driver role; traffic pairs
require two drivers. Pedestrian scenes require a pedestrian initiator. Movement
and shelter actions are proposals without guessed routes. Fictional exchanges
contain only abstract token transfers, with no real-world crime instructions.

## Independent intentions and lifecycle

Each intention references an exact actor generation and district, an archetype
(`social`, `private`, `helpful`, `hurried`, `commuter`, `opportunist`, `dealer`,
`buyer`), willingness 0..100 and mobility `pedestrian` or `driver`. Optional bag
bindings are `pocket`, `stock`, `stash`, `property_bag`. Bindings must match
existing inventory ownership and bag purpose. Willingness is eligibility for
ambient simulation participation, not a legal judgment about a fictional act.

Each actor has its own seeded goal stream, clamped need, mood and cooldown.
Preferences affect participation; only dealer/buyer pairs form a fictional deal,
and only opportunist initiators generate theft/mugging/robbery. All can still
participate in ordinary life. Automatic scheduling selects NPCs exclusively;
players/police are never auto-assigned as encounter participants. Current actors
must be available, ambient, unprotected, within 6 m of each other and in the same
authored district. A global seeded integer stream selects opportunities and
weighted participants in stable order. Same seed/input/order of frames is
repeatable, including across actor-list reordering.

Scenes last 2–8 seconds, then complete, fail, or cancel. Participants cool down
and local intent state changes. Completion rechecks the whole participant set,
roles, district revision, bindings, availability, generations and locality.
Protected actors, mission/cutscene/menu/unknown/native contexts, slot/session
changes, disappearance, profile changes and large time jumps cancel pending
work. No completion award occurs through these interruptions. Already committed
inventory remains conserved and its receipts remain retained.

## World JSON

The format is separate from v1 manual event scenarios. See `examples/world/` for
complete original fixtures. Root fields are `schema_version: 2`, `name`, `seed`
(unsigned 64-bit integer), `context`, `actors`, `intentions`, `environment`,
optional `districts`, optional initial `bags`, `frames`, optional `expectations`.
Files are at most 1 MiB, with <=4096 frames, <=64 actors/intentions/bags.

Each frame needs `id` and `at_ms`. Optional complete overrides are `context`,
`actors`, `intentions`, `environment`; omission uses root defaults. An `update`
replaces one existing district with a strictly newer profile. A replay of the
same update/frame is idempotent. The `request` field holds an abstract player
choice. Unknown fields and self-declared native/completion proof are rejected.

The `--check` option compares manually specified `expectations.summary` counts
and `expectations.bags` item balances. Reports include all steps, lifecycle/rule
effects, intentions, state/work counts and before/after inventory. They do not
present these synthetic outputs as an unmodified-game baseline.

## Voluntary player branches

`request` has `kind`, `actor` (a player generation), and either a `target` for
`dealer_mugging` or an original `encounter` ID for the other choices:

| Choice | Abstract outcome |
| --- | --- |
| dealer_mugging | Explicit request in an eligible fictional gang area; on verified simulated completion, one existing fictional token moves from dealer stock to the existing player's stash |
| ignore | Observe/ignore an original robbery; no reward or change to its evidence |
| help_victim | Before loss completes, voluntarily deescalate/cancel it; after a committed loss, propose verified restitution to the original victim; no player payment or forced combat |
| rob_robber | Requires a committed original property claim; a new player-attributed robbery moves that existing claim into the player's existing stash on completion |

Helping never accuses the player or clears the original offender's report.
Secondary robbery has its own victim/witness/police chain; returning property
later does not erase that offense. The original victim's ownership claim follows
the transferred fictional units until restitution. Missing stash, full capacity,
stale revisions, absent participants or consumed claims refuse transfer.
