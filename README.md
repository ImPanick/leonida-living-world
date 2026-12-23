# Leonida Living World

## What is it?

A living-world mod project aimed at making Leonida feel inhabited: ordinary life dominates, trouble happens occasionally, people react to one another, and you choose when to get involved. The current SDK adapter is experimental.

## What does it do?

**Current SDK adapter**

- Rare, staged NPC exchanges: greetings, disagreements, small groups, offers of help, and courtesy pauses.
- Player-calibrated social areas, time/rain weighting, density controls and cooldowns. Offer nearby help or let the NPCs continue without you.

**Modeled offline — awaiting native game bindings**

- District-specific ambient life, regional NPC roles, gatherings, lost property, breakdowns, pedestrian behavior and traffic courtesy.
- Rare NPC-to-NPC fictional deals, theft, muggings, robberies, residential/commercial burglary and breaking-and-entering. Affluent district profiles have lower, nonzero crime.
- Witness reports and fair police investigation rules for NPC offenders as well as the player, based on what witnesses actually saw or heard.
- Choices to ignore, intervene, intercept, rob fictional robbers, or recover/return encounter property. Isolated burglary loot and once-only transfer rules are modeled without consuming player or quest valuables.
- Configurable density, district weights, cooldowns, event budgets and optional modules.

**Planned game integration:** bring the modeled crime, witnesses, cops responding to NPCs, pursuit/arrest outcomes and verified existing-stash rewards into the game through supported interfaces. These are not live gameplay features yet.

See the [full feature overview and status](docs/features.md).

## How to use it in the game?

**PageUp** opens Living World: enable offline story social encounters, choose density, and optionally capture your current area with a social profile. **PageDown** greets an idle NPC. Use the contextual prompt or **End** to offer help in an eligible social scene; **Home** dismisses the prompt while NPCs continue. Areas reset on reload.

## How to install it?

[Build the add-on](docs/installation.md), then, with the game closed, copy `LeonidaLivingWorld.asi` beside your existing `ViceHook.dll` and menu host. Restart to load; remove that `.asi` with the game closed to uninstall. Targets ViceHook 0.16.0 and 0.31.0; runtime validation is pending. [Compatibility](docs/compatibility.md).
