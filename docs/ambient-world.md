# Offline ambient world

```sh
python3 -m leonida_living_world world examples/world/burglary_interception.json --config configs/world.toml --check
python3 -m leonida_living_world world examples/world/quiet_life.json --config configs/world.toml --check
```

Reports are `standalone_synthetic`, `native_verified: false`. They are inert data,
separate from the native [social adapter](native-adapter.md). Demonstration
fixtures deliberately accelerate selected categories to make branches repeatable;
they are not the default world rates or observations of GTA VI.

## Rare, contextual opportunities

The four authored schematic profiles are Meadow Arcade (affluent residential
social/help), Lantern Quay (quiet commercial traffic/help), Cinder Yard (mixed
ordinary life with relatively more fictional crime), and Rivet Market (daytime
social/commercial mix). None is a game location. Meadow and Lantern have lower,
**nonzero** crime weights. Ordinary life accounts for over 80% of their authored
clear-afternoon event-weight distributions, including the higher-crime profiles.

A profile has `id`, increasing `revision`, printable `label`, `activity` 0..10000,
category `weights` 0..1000, time/weather percentage multipliers 0..1000, `locations`
(1..4 of residential/commercial/public/industrial), and `regional_weights` for
actor archetypes. `gang_area` is an authored fictional setting flag used by the
explicit dealer-mugging choice; it is no longer required for ordinary crime
weights. Supply 1..16 validated profiles or omit `districts` for the defaults.

Authored base activities are 120/100/240/180 chances per 10,000. With density 50,
clear afternoon and the default five-second interval, that is respectively
0.6/0.5/1.2/0.9% of opportunities before cooldowns, budgets or actor eligibility.
Most opportunities produce nothing. No fixed scene is installed at any location.

The environment supplies district, density 0..100, time (morning/afternoon/evening/night),
weather (clear/rain/storm), focus coordinates in millimetres, and known/visible
scene flags. The focus is an observer region, not a compulsory player target.
Chance is the floored `min(10000, activity*density*time_percent*weather_percent/1000000)`.
Night multiplies crime weights by 150% and greeting/gathering by 60%. Rain/storm
multiplies shelter/help/breakdown by 180%, gathering/deal by 25%, and other
weights by 80%, floored to integers with a minimum of one for a positive enabled category. Explicit opt-out/location zeros remain zero. Zero density/activity or crime opt-out
prevents the corresponding events.

Each interval permits at most one draw, with no catch-up burst. Default gates:
10-second global cooldown, 45-second district cooldown, 120-second district crime
cooldown, at most three random starts in a sixty-second window, eight active
encounters globally/four per district. Quiet areas use different mixtures rather
than uniform encounters. Participants must be visible and within the configured
0..60-metre observation range, as well as within six metres of each other.
Unknown visibility blocks new work and cancels pending outcomes. Explicit player
continuations may bypass random-event cooldowns, but not entity/concurrency,
locality, protection or completion checks. See [configuration](configuration.md).

## NPC agency and categories

Each intention names an exact actor generation, district, archetype, willingness
0..100 and mobility pedestrian/driver. Archetypes: social, private, helpful,
hurried, commuter, opportunist, dealer, buyer, resident, visitor, worker.
Optional `home_district` refers to an existing fictional profile; supplied visitors
can arrive from a different higher-crime profile. The engine never spawns or
infers a real-world demographic. Regional weights bias local role selection;
supplied roles retain a minimum nonzero regional factor so omission does not
invalidate an explicitly supplied actor. Per-actor seeded goals/need/mood and
cooldowns remain independent. Optional bag bindings retain ownership/type checks.

Life categories: greeting, argument, gathering, lost_property, breakdown, help,
pedestrian_yield, pedestrian_pause, traffic_yield, traffic_courtesy, shelter.
Fictional crime categories: fictional_deal, theft, mugging, robbery,
residential_burglary, commercial_burglary, breaking_and_entering. Crimes use
abstract labels/outcomes without actionable real-world methods. Residential and
commercial burglary require their corresponding location profile. Driver and
pedestrian roles gate relevant life categories; gatherings require three NPCs.
Only opportunists initiate property crimes; dealer/buyer roles gate exchanges.
Player and police actors are never selected as random participants.

Every active encounter revalidates roles, availability, exact generations,
bindings, district revision, visibility/locality and protected context before its
2..8-second completion. Disappearance, mission/menu/cutscene, session/slot change,
unknown/native/online context and large time gaps cancel pending work. Cancelled
props return to reserve. A reset also establishes a quiet recovery interval.
Witnesses use consistent sight/hearing rules; hearing alone does not identify a
suspect. Calls and finite investigation proposals target the observed offender,
NPC or player. The engine does not invent pursuit/arrest or combat outcomes.

## Voluntary outcomes

`request` includes `kind`, a player-generation `actor`, and either dealer `target`
or original `encounter` id. Ignoring and helping never force combat.

| Choice | Robbery | Burglary |
| --- | --- | --- |
| ignore | Leaves the scene and original evidence alone | Unclaimed encounter props return on expiry/completion |
| help_victim | Active scene cancels without payment; completed property loss may be restituted | Active scene cancels, returns prop reserve, no player award |
| rob_robber | Requires committed property claim; separate player-attributed offense | Active scene branches to a new player-attributed abstract robbery; optional isolated prop receipt after validation |
| intercept_loot | Unavailable | Active scene branches to a noncombat recovery; optional isolated prop receipt after validation |

`dealer_mugging` remains an explicit fictional-gang-area choice. Its standalone
atomic adapter can move existing fictional contraband into an existing synthetic
stash after completion. No native game award is authorized by that proof.

Burglary **never uses player stash, mission valuables, saved rewards or other
inventory bags as a source**. A separate finite pool starts with 64 synthetic
encounter tokens. At most eight are in escrow; receipts cap at 128 and never
evict. Reserve + escrow + awards always equals initial stock. An interception
revalidates the player and original NPC generations for two seconds, then records
one synthetic receipt; retries cannot duplicate it. Inventory-off and encounter
loot-off gates are independent. These receipts are not items in the player's
existing stash. `NativeLootUnavailable` refuses actual game awards until a
supported atomic completion/transfer binding is established.

## Input and reports

World JSON uses `schema_version: 2`, name, seed (unsigned 64-bit), context,
actors, intentions, environment, optional districts/bags, frames, expectations.
At most 1 MiB, 4096 frames, 64 actors/intentions/bags, sixteen profiles. Unknown
fields and caller-asserted native completion are rejected. Each frame has id and
at_ms; complete overrides use root defaults when omitted, not prior frame values.
`update` replaces an existing profile with a higher revision; same-frame replay
is idempotent. `--check` compares explicit summary and bag expectations.
Reports include lifecycle/rules, work/state counts, independent goals, inventory
balances and separate encounter-loot conservation. They are not vanilla-game
baseline measurements.
