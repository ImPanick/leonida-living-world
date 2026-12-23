# Leonida Living World

## What is it?

A livelier Leonida where NPCs have their own lives—and you decide whether to walk past or step in. An experimental living-world mod project.

## What does it do?

**Experimental** features await in-game validation. **Offline model** means simulated only, not gameplay yet.

- **NPCs carry on without you** *(experimental)* — staged exchanges, disagreements, small groups, offers of help and courtesy pauses.
- **Different areas, different rhythms** *(experimental; wider districts modeled offline)* — social profiles, time/rain weighting, density controls and cooldowns keep encounters rare and varied.
- **Trouble between NPCs** *(offline model)* — fictional drug deals, theft, muggings, robberies, home/shop burglaries and break-ins.
- **Cops respond to NPC offenders too** *(offline model)* — witnesses report what they saw or heard; police investigate fairly. Pursuit/arrest integration is planned.
- **Walk past or step in** — optional social help *(experimental)*; help victims, intercept, rob fictional robbers, or recover/return property *(offline model)*.
- **Encounter loot protects your progress** *(offline model)* — isolated encounter-owned items and once-only transfer rules keep original player and quest valuables out of the loot pool.

[Full feature overview and development status](docs/features.md).

## How to use it in the game?

**PageUp:** enable offline story social encounters, choose density and optionally capture a social area. **PageDown:** greet an idle NPC. **End/context prompt:** offer help in an eligible social scene. **Home:** dismiss the prompt while NPCs continue. Areas reset on reload.

## How to install it?

[Build the add-on](docs/installation.md) for ViceHook **0.16.0 or 0.31.0**. With the game closed, copy `LeonidaLivingWorld.asi` beside your existing `ViceHook.dll` and menu host; restart to load. To uninstall, close the game and remove that `.asi`. Runtime validation is pending. [Compatibility](docs/compatibility.md).
