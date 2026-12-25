# Living World feature overview

Living World is meant to create a city where people have reasons to interact,
ordinary life predominates, and occasional trouble can unfold without revolving
around the player. District character, time, weather, crowds and local history
should influence what happens. You can watch, walk away, help, or become involved
and face consequences that follow your own actions.

The project has three distinct stages. **SDK adapter** means a concrete path in
the current C++ add-on, with game runtime validation still pending. Its gameplay
paths are currently gated: neither reviewed SDK supplies authoritative offline
session proof. Local menus and the separate simulation remain usable. **Offline
model** means implemented rules in the separate simulation, awaiting supported
game bindings. **Planned** means a part of the vision that is not implemented as
a live game feature. The offline models do not execute their crimes, police
responses or item transfers in GTA VI.

## Everyday life with local character

People should greet each other, disagree, gather, offer help, ask for space and
carry on with their day. A quiet residential area should have a different mix
from a busy market or an evening social spot. Lost property, breakdowns, courtesy
and small aftermath exchanges give ordinary life room alongside rarer crimes.

The current adapter implements staged social exchanges using short facing/waiting
requests and original subtitle narration. NPCs can interact without the player;
nearby help and dismissal are optional. The player can calibrate session-only
social areas and choose density. Live time/rain and actor/area/global cooldowns
shape opportunities. These areas are player-defined regions, not a built-in
mapping of the game's named districts. See [current encounter controls](native-encounters.md).

The wider offline model adds authored/supplied district profiles, regional roles,
visitors from other fictional districts, independent intentions, need/mood,
gatherings, lost property, assistance, breakdowns, shelter and varied pedestrian
or traffic behavior. Configurable weights, density, time/weather, distance,
visibility, cooldowns and event budgets keep encounters occasional and varied.

## Occasional NPC crime and fair reactions

The vision includes rare fictional NPC-to-NPC deals, theft, muggings and separate
robberies, plus residential/commercial burglary and breaking-and-entering.
Ordinary life stays predominant. Affluent profiles have lower crime incidence,
with a nonzero chance of trouble; other districts use different mixtures and
local roles. Scenes are emergent opportunities, not fixed attractions or constant
player ambushes. Crime outcomes stay abstract and contain no real-world methods.

Those categories and their weighted scheduling are implemented **offline**.
Witnesses distinguish direct sight from hearing, retain what they observed and
report attributable acts. Police investigation rules can respond to NPC crime
under the same evidence rules as player crime. Helping does not erase the
original offender's report, and a new offense by the player has its own attribution.

Native crime observation, witness calls and suspect-specific police response
still need supported bindings. Pursuit/arrest outcomes through the game's own
mechanics are **planned**; they are not implemented native features or completed
outcomes in the current offline model. No player wanted-level substitute stands
in for NPC policing.

## Player agency and protected encounter loot

The intended choices are to ignore a scene, intervene to help a victim, intercept
an encounter, rob the fictional robbers, or recover and return property. An
explicit fictional dealer-mugging branch is also modeled. Intervention is
voluntary; the design does not require forced combat or payment for helping.

The **offline model** implements these branches with local participant checks,
preserved witness evidence, ownership claims and restitution. Burglary uses a
finite, isolated pool of synthetic encounter-owned props. Interception can
consume one completion once; cancellation returns unclaimed props. The original
player stash and mission valuables are never burglary sources. Separate simulated
existing-bag transfers enforce conservation and idempotency.

The native goal is encounter-specific loot and verified awards into an existing
stash without consuming original player loot, quest valuables or saved rewards.
That needs supported atomic completion/transfer authority. The current native
adapter makes **no** crime-loot or stash award. Offline receipts do not authorize
real game items. See [transaction rules](transactions.md).

## Feature status at a glance

| Area | Current SDK adapter | Offline model / planned work |
| --- | --- | --- |
| Social life | Staged NPC exchanges, disagreements, groups, help offers, courtesy pauses; optional player help/dismissal | Broader dialogue, local intentions, mood and aftermath rules modeled |
| District variety | Player-calibrated social regions; live clock/rain influence | Authored/supplied fictional district profiles, regional roles and visitors modeled; native district mapping awaits integration |
| Encounter frequency | Off/Rare/Occasional density and bounded actor/area/global cooldowns | Configurable weights, time/weather/density, range/visibility and event budgets modeled |
| Pedestrians/traffic | Brief social courtesy requests | Yield, wait/detour, breakdown/courtesy and evidence-based collision responsibility modeled; navigation/traffic integration awaits bindings |
| NPC crime | Awaiting native integration | Deals, theft, mugging, robbery, residential/commercial burglary and breaking-and-entering modeled |
| Witnesses/police | Awaiting native integration | Sight/hearing reports, fair NPC/player attribution and finite investigation responses modeled |
| Pursuit/arrest | Planned through supported game mechanics | No completed pursuit/arrest system claimed |
| Intervention/recovery | Help or dismiss an eligible social scene | Ignore/help/intercept/secondary robbery/restitution branches modeled |
| Encounter loot/stash | Native awards unavailable | Finite isolated burglary props, once-only receipts and conserved simulated bag transfers implemented |
| Protection | Context/entity checks and revalidation before short requests | Mission/session/slot/generation/profile cancellation rules modeled; native quest/save safety still needs runtime validation |

## Using the project

Use the [installation guide](installation.md) and [native encounter guide](native-encounters.md)
for the current add-on's actual controls. The [ambient-world guide](ambient-world.md)
and [CLI user guide](user-guide.md) describe the separate offline models.
[Configuration](configuration.md) covers each surface's controls and opt-ins;
[compatibility](compatibility.md) explains the remaining integration boundaries.
