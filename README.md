![Leonida Living World — original dusk city block, NPC groups and street lights; NPCs live, you choose when to step in](assets/banner.svg)

![Experimental source build](assets/status-build.svg) [![Offline CI checks](assets/status-checks.svg)](https://github.com/ImPanick/leonida-living-world/actions/workflows/ci.yml) [![Live runner compatibility unverified](assets/status-runtime.svg)](docs/compatibility.md) [![ViceHook targets 0.16.0 or 0.31.0; not live tested](assets/status-hook.svg)](docs/installation.md)

## What is it?

A livelier Leonida where NPCs have their own lives—and you decide whether to walk past or step in. An experimental living-world mod project.

## What does it do?

**Experimental** social features are implemented but gameplay is gated pending host-verified offline authorization. **Offline model** means simulated only, not gameplay yet.

- **NPCs carry on without you** *(experimental)* — staged exchanges, disagreements, small groups, offers of help and courtesy pauses.
- **Different areas, different rhythms** *(experimental; wider districts modeled offline)* — social profiles, time/rain weighting, density controls and cooldowns keep encounters rare and varied.
- **Trouble between NPCs** *(offline model)* — fictional drug deals, theft, muggings, robberies, home/shop burglaries and break-ins.
- **Cops respond to NPC offenders too** *(offline model)* — witnesses report what they saw or heard; police investigate fairly. Pursuit/arrest integration is planned.
- **Walk past or step in** — optional social help *(experimental)*; help victims, intercept, rob fictional robbers, or recover/return property *(offline model)*.
- **Encounter loot protects your progress** *(offline model)* — isolated encounter-owned items and once-only transfer rules keep original player and quest valuables out of the loot pool.

[Full feature overview and development status](docs/features.md).

## How to use it in the game?

**PageUp:** open the menu. Gameplay controls stay gated until a supported host can verify offline story mode. Implemented controls behind that gate: **PageDown** greets; **End/context prompt** offers help; **Home** dismisses the prompt. Density and area settings are in the menu; areas reset on reload.

## How to install it?

**Source-build installation:** [build the add-on](docs/installation.md) for ViceHook **0.16.0 or 0.31.0**. With the game closed, copy `LeonidaLivingWorld.asi` into your **existing ViceHook mods directory**, beside `ViceHook.dll` and the menu host; restart to load. To uninstall, close the game and remove that `.asi`. Runtime validation is pending. [Compatibility](docs/compatibility.md).

> **Legal:** Independently developed, unofficial mod for authorized offline single-player use only. Original project code is [MIT-licensed](LICENSE). ViceHook is a separately installed prerequisite; no game files, proprietary assets, loaders or circumvention tools are distributed. Rockstar Games and Take-Two retain their respective rights; no affiliation or endorsement. See [NOTICE.md](NOTICE.md) for third-party attribution.
