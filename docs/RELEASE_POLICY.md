# Permanent contribution and release guardrails

Preserve the living-world vision and modular architecture. Gate unsafe operations
when host capabilities are missing; retain their implementation and authored
offline simulations. Never describe a mock, cross-build or inferred mode as live
game validation. Keep the README's original art, four player sections and compact
legal footer; detailed evidence belongs outside it.

## Provenance and allowed dependencies

- Review each inbound contribution's origin, rights, dependency changes and
  generated output. Accept original code/art or documented compatible material;
  record authorship, source, version, license and adaptation in NOTICE.md. Do not
  import unknown snippets, game assets, proprietary/leaked code, game binaries,
  extracted data, fonts or screenshots.
- Original project material remains MIT, copyright ImPanick. Preserve others'
  applicable licenses and credits without relicensing their work. Public project
  commit attribution uses only ImPanick and the verified GitHub no-reply address.
- ViceHook is external and independently installed. Do not ship its runtime,
  loaders, menu host, headers or import library. SDK downloads are explicit,
  hash-pinned build prerequisites; extract only reviewed headers/import library
  and license records. Do not execute downloaded runtimes or installers.
- Do not add DRM/anti-cheat circumvention, protection bypasses, online features,
  proprietary memory discovery, invented native IDs, game-file edits or runner
  deployment. Review only documented public interfaces and authored fixtures.

| Approved material | Scope | License/notice |
| --- | --- | --- |
| Original simulation, adapter, docs and vectors | This project | Root MIT, ImPanick |
| ViceHook SDK 0.16.0 / 0.31.0 | External build-only headers and import library; wrapper code in optional add-on | SDK MIT notice in `licenses/ViceHook-MIT.txt` |
| NativeDB-derived names/IDs/signatures | Selected generated bindings and wrapper calls in optional add-on | CC BY 4.0 attribution, source and adaptation in root NOTICE.md |
| Zig 0.13.0 / LLVM C++ support / MinGW-w64 runtime | External compiler; applicable statically linked support in optional add-on | Retained MIT, Apache 2.0 with LLVM exceptions/legacy records and MinGW ZPL 2.1 exception statement; inspect actual linked components before binary publication |
| Python standard library | Independently installed runtime prerequisite | Do not bundle interpreter/toolchain executables |

## Offline execution boundary

Gameplay reads and effects require fresh, authoritative host-reported offline
story mode and a nonzero session identity. A user checkbox, recognized build,
readable story flow, network reachability or caller-supplied simulation receipt is
not proof. Unknown/online/transitioning mode, lost capability or changed session
must stop further gameplay calls, cancel local pending work and disarm actions.
Latch the loss until an explicit rearm with fresh valid host proof; recovery of
one sample must not silently reactivate gameplay.
Recheck before every gameplay native and immediately before every effect. Clean
up only owned HUD resources using still-supported exports; do not clear arbitrary
NPC tasks. Already issued bounded tasks cannot be proven undone by a fixture.

The reviewed SDKs expose no documented authoritative offline/session/transition
authorization contract. Their production adapter therefore keeps gameplay gated;
local menus and the independent simulation remain usable. A fixture-only provider
tests the retained gameplay paths. Never ship a build using that test provider or
turn a manual confirmation into runtime authorization. A future provider needs a
documented public contract, transition/loss tests and separate runtime acceptance.

## Packaging and CI

Public source uses `tools/public_archive.py`'s deterministic allowlist, rejects
symlinks, private notes, binary files and unreviewed assets, and is tested after a
clean extraction. Keep `.development/` ignored from the first commit. Stage and
audit exact public content before publishing; never archive a workspace wholesale.

Python wheels and source packages retain LICENSE, NOTICE.md and scoped third-party
license records. The native package uses `tools/native_distribution.py`'s exact
inventory: the project-owned `LeonidaLivingWorld.asi`, those legal records, a build
report and a deterministic hash manifest. An ASI is a project plugin, not a bundled loader;
all other binaries, archives, game files, SDK headers/import libraries, runners
and installers are forbidden. Verify PE target, hashes, source references, license
bytes and exact paths. These checks establish package integrity, not legal title.
Reject source/SDK changes during compilation and symlinked package inputs or
archive destinations. Keep build records tied to the actual compiled inputs.

CI must test offline rules/CLI, production default-denial and simulated authorized
entry points, negative mode/transition/capability cases, source privacy/history,
source extraction, wheel install/uninstall and native output inventory/notices
for both SDK pins. No upload or release step may publish raw build directories.
Any future CI artifact/release must use a verified distribution ZIP and preserve
notices. Review actual output, download manifests and nested archives. Report old
downloadable artifacts missing notices; do not delete or rewrite them without
explicit authorization. Do not publish playable claims before authorized runtime
validation. Preserve branch history; never merge gameplay branches for paperwork.

These guardrails reduce specific redistribution and execution risks. They do not
establish immunity from legal claims or replace review of a changed dependency,
interface, license or distribution plan.
