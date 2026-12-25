# Installation and removal

## Build the experimental add-on

Installation currently uses a **source build**. There is no public binary release,
and the CI workflow runs checks without publishing an installable artifact.
Its compile job is not a download/install route.

The documented build path is Linux with Python 3.11+, `g++`, and Zig 0.13.0.
Create a virtual environment in a fresh source checkout, then run:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install ziglang==0.13.0
.venv/bin/python tools/native_build.py fetch-sdk --sdk build/sdk
.venv/bin/python tools/native_build.py test --sdk build/sdk
.venv/bin/python tools/native_build.py build --sdk build/sdk
```

Fetching checks the pinned official 0.16.0 release SHA-256 and extracts only the
public SDK headers, import library and legal records into ignored `build/sdk`. It does not
install or execute ViceHook. Subsequent fixture tests and compilation run offline.
For the separately reviewed 0.31.0 SDK, add `--sdk-version 0.31.0` to each fetch/test/build command and choose a fresh SDK directory. Both versions have independent release and file hashes; intermediate or future versions are refused.

If you already have the exact SDK, use its directory as `--sdk`; all five files
must match the pinned release bytes, and LICENSE/NOTICE must match the reviewed
tag (line endings normalized). A changed SDK fails rather than silently building
against different signatures. Output: `build/native/LeonidaLivingWorld.asi`,
adjacent legal records and `LeonidaLivingWorld-experimental.zip`. The ZIP contains
only the project plugin, LICENSE, NOTICE.md, six scoped third-party license
records, build report and hash manifest; no SDK/runtime/loader is included.
Verify it with `python3 tools/native_distribution.py verify build/native/LeonidaLivingWorld-experimental.zip`.
Keep the complete ZIP and its notices together for any redistribution. A public
binary release still requires the linked-component review in [release policy](RELEASE_POLICY.md).

With an authorized offline story installation already configured for ViceHook
0.16.0 or 0.31.0 and a compatible menu host, close the game and copy **only** this `.asi`
beside the existing `ViceHook.dll` in that installation's mods directory. This
destination is `<your active ViceHook mods directory>/LeonidaLivingWorld.asi`:
the directory already containing the `ViceHook.dll` and menu host you actually
load. It is not a universal game-root path. This placement follows the upstream [manual plugin installation contract](https://github.com/0x000NULL/vicehook/blob/b0992801087c635fb814ad86db1603e0095e791e/docs/INSTALL.md).
No script here discovers a game directory or installs dependencies into one.
Keep LICENSE, NOTICE.md and the `licenses/` records in your own
`LeonidaLivingWorld-notices/` directory alongside the plugin; do not overwrite
another mod's notices. To remove that optional directory, delete only the one
you created for this project. Build caches/SDK files are not installation files.
Restart and press PageUp for the local menu. Gameplay remains gated because these
SDKs cannot supply host-verified offline/session authorization; enabling an item
does not bypass that requirement. The controls below describe retained gameplay
implementation exercised by authored host fixtures, not a playable claim.
PageDown requests a nearby greeting. Menu toggles control greetings, ambient
social pairs and Off/Rare/Occasional frequency. End or the contextual prompt offers optional help; Home dismisses the prompt. Configure up to sixteen social areas by choosing a profile and capturing your current position. Settings and areas reset on reload. See [encounter controls and rarity](native-encounters.md).

To update, close the game and replace only `LeonidaLivingWorld.asi` with the
newly built version. To uninstall, close the game and remove only that file.
Other mods and the SDK/loader remain under their own installation instructions.
No native persistence or save migration is used. See the
[adapter contract](native-adapter.md) for the supported slice and unverified
runtime acceptance. The build is not a runtime certification.

## Offline CLI

Python 3.11+ with SQLite can run the source directly:

```sh
python3 -m leonida_living_world --help
python3 -m leonida_living_world world examples/world/burglary_interception.json --config configs/world.toml --check
```

These commands simulate rules and cannot load the add-on or change a game.
Optional package install in a separate virtual environment:

```sh
python3 -m venv .venv-cli
.venv-cli/bin/python -m pip install .
.venv-cli/bin/living-world --help
```

On Windows substitute `.venv-cli\Scripts\python.exe` and
`.venv-cli\Scripts\living-world.exe`. Building needs setuptools 77+; runtime uses
only the standard library. For an offline build with packaging tools installed,
use `python3 -m pip wheel --no-build-isolation --no-deps --wheel-dir /tmp/living-world-wheels .`,
then `pip install --no-index --no-deps /path/to/the-wheel.whl` in the target venv.
Examples and configuration stay in the source tree; pass explicit paths when
using an installed console elsewhere.

CLI modules default off; `configs/world.toml` opts in for synthetic fixtures.
Input schema v1 (manual) and v2 (world) remain separate. SQLite schema v1 refuses
unknown versions; there are no native save migrations. Preserve your reports
and scenarios outside the checkout when upgrading. Uninstall with
`.venv-cli/bin/python -m pip uninstall leonida-living-world`, or remove that
virtual environment. Separately saved reports and synthetic journals are retained.
Direct-source use is removed by deleting its extracted directory.
