# Rules

The engine implements an explicit synthetic policy. It reads complete facts
from its caller and produces proposals; it does not discover facts in a game.
Actor role never changes the responsibility rule or evidence threshold.

## Social and pedestrian scenes

Greeting/dialogue proposals require participants within 6 m. Original text varies
by tone and recent replies. The first three replies in a 30 s window can greet
or give synthetic directions; further replies politely decline. A 5 s cooldown
limits responses. Rude tone or remembered harm produces caution, never an
offense, aggression or police report. Directions refer to an invented public
square, not a game map. A justified apology softens local social context.

A sidewalk response requires participants within 4 m. An obstruction under 3 s
causes waiting, 3–6 s a polite space request, and 6 s or more a supplied safe
detour or continued waiting. The same cooldown bounds repeated proposals. The
caller must supply whether a detour exists; this engine contains no navigation
graph or movement executor. Standing, greeting and obstruction are harmless
event kinds and cannot become crimes through repetition.

## Collision and aftermath

Incomplete evidence leaves responsibility unresolved. Complete evidence uses
this ordered policy: both parties breached -> 50/50; exactly one breached ->
that participant; otherwise the rear-contact vehicle, the vehicle moving into a
parked vehicle, or the participant without right of way. Missing distinguishing
facts remain unresolved. Shares are synthetic policy weights. No traffic-law
determination is made.

A minor collision proposes an exchange of details. Injury or impact over
5000 mm/s proposes checking for injury. Neither creates an offense; only an
explicit typed `crime` event can enter the police chain. One eligible visual
bystander may express concern or offer help when aftermath is enabled. A known
incident's participants may apologize, help, exchange repair details or leave.
Each actor/action pair is acknowledged once. Only a responsible party may
apologize. These acknowledgments preserve the incident's observations/reports.

## Witness knowledge

Only current, ambient, unprotected actors other than the offender observe.
Visual perception is a deterministic 30 m inclusive radius and 180-degree cone
with nonnegative forward dot product; `occluded_from` blocks sight. Visible
identity is simplified to the exact actor generation with confidence 100.
Within 20 m, a witness without sight can hear with confidence 25 and **no
identified suspect**. Outside both ranges there is no observation. This is a
synthetic geometry model, not measured game perception or acoustics.

Observations sort by confidence descending, squared distance ascending, then
actor reference. At most eight are kept. Victims can witness/report. A directly
seeing police officer can report immediately; other witnesses wait 1500 ms.
Unsubmitted reports require the same eligible generation and continued reporting
ability. Submitted testimony survives witness departure. Reused handles do not
inherit testimony. Every witness reports a given incident at most once.

## Fair local police response

One reported crime can produce at most one response. An eligible existing,
available officer within 100 m of the incident is selected in reference order,
excluding the offender and officers on cooldown. No new officers are spawned.
An identified sight report (confidence at least 75) can target the current
offender generation still within 100 m of the incident. Hearing alone or a
missing, distant or reused offender leads to a
location inquiry with a null target. No witness means no police knowledge.

Assault/dangerous-driving reports propose separation and investigation; theft/
vandalism reports propose contact and investigation. Both NPCs and players use
the identical evidence chain. There are no attack, automatic arrest, pursuit,
wanted-level or retaliation effects. A response lasts 4 s and its officer then
cools down 10 s; at most four responses are active. Pending reports expire after
15 s. Apology and departure never erase evidence.

## Memory and bounds

Pair, incident and replay memory is session-only, with default 120 s lifetimes.
Protected/nonambient participants, unsafe whole-scene context, slot/session
changes and large time jumps clear pending work as described in
[Configuration](configuration.md). The engine does no catch-up work or persistent
city simulation. Missing officers release their inert active proposals.

Work is bounded by fixed capacities: prune at most 512 replay, 128 pair, 64
incident and 64 cooldown entries; perform at most one 64-actor perception pass
and sort; service at most 64 existing incidents plus one new crime, each with at
most eight witnesses and a scan of at most 64 officers. Emit at most 16 effects.
This is an operation bound, not a wall-clock or real-time guarantee. Optional
`python3 tests/benchmark.py` reports host CPU/wall timings and memory separately
from any native claim.
