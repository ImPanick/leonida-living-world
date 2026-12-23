# Contributing and source export

Use original code, text and synthetic facts only. Keep the module CLI usable
without a game, network or external runtime packages. Add domain tests for a
changed rule or lifecycle invariant. Do not infer native support from a fixture.

```sh
python3 -m unittest discover -s tests -v
python3 -m leonida_living_world compare examples/harmless_repetition.json --config configs/demo.toml --check
```

Local Git is needed for release/privacy tests. They create disposable repositories
and exercise real commits/hooks and archives. Domain/CLI tests use the standard
library. The optional benchmark is `python3 tests/benchmark.py`; its measurements
describe the host and fixture only, with memory instrumentation identified.

In a Git checkout, enable the supplied private-source guard:

```sh
chmod +x .githooks/pre-commit
git config core.hooksPath .githooks
python3 tools/public_archive.py check-index
```

Private local planning and runtime records belong in the ignored `.development/`
directory. Never force-add them, put them in public documentation, or manually
archive the whole working directory. The hook rejects private/hidden paths,
renamed private-document markers, symlinks/submodules and unapproved file types.
Ignore/export-ignore rules and source-package pruning provide additional guards.
Hooks can be disabled deliberately, so use the supported export command as well.

After reviewing and committing public changes, export a new ZIP outside the
repository:

```sh
python3 tools/public_archive.py export /tmp/living-world-public-source.zip
```

The exporter audits committed blobs and the index, requires a clean public tree,
and writes only allowlisted source/configuration/documentation/tests. It refuses
existing output paths and has deterministic member order, timestamps and modes.
It excludes Git metadata, private records, caches, wheels and working files.
Extracted ZIPs contain no repository metadata; initialize a fresh Git repository
and enable the hook if developing from an archive. The chmod step restores the
POSIX executable bit when an extractor did not preserve it. No command publishes
to GitHub.

## Automated checks

GitHub Actions runs deterministic offline tests and public-history/archive audits
on Linux with Python 3.11, 3.12 and 3.13. A separate Python 3.12 job bootstraps
pinned packaging tools, then disables package indexes for wheel/sdist build,
isolated console checks, persistent synthetic transfer retry/reopen and uninstall.
Checkout/setup actions are pinned to full reviewed commit IDs, checkout
credentials are not persisted, and workflow permissions are read-only.

Run the same checks locally in a committed checkout:

```sh
python3 tools/ci_checks.py audit
python3 tools/ci_checks.py test
python3 tools/ci_checks.py extract
python3 tools/ci_checks.py package
```

`package` requires installed setuptools/wheel. Dependency bootstrap and GitHub
checkout/setup need network access; project tests and package lifecycle checks
need none. A native build job bootstraps Zig 0.13.0 and the SHA-256-verified public SDKs 0.16.0 and 0.31.0, then runs offline C++ policy/actual entry-point host fixtures and cross-builds an x64 ASI. Local `tools/native_build.py test --sdk build/sdk` and `build --sdk build/sdk` perform these checks. Use `--sdk-version 0.31.0` for its separately pinned SDK. No CI job runs a game. Checks validate simulated behavior and compilation only. Inspect the actual workflow
run before claiming CI passed; these checks establish no native compatibility.
