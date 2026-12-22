# Installation

Extract the public source archive and open a terminal in `leonida-living-world`.
Python 3.11+ is required. Run `python3 -m leonida_living_world --help`. On systems
where Python is named `python` or `py`, substitute that command. The source tree
can run directly without pip, network access or any game installation.

For an optional isolated package installation:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install .
.venv/bin/living-world --help
```

On Windows use `.venv\Scripts\python.exe` and
`.venv\Scripts\living-world.exe`. Building a package needs pip and setuptools
77+; build isolation may download packaging tools. Runtime uses only the Python
standard library, including SQLite support (`sqlite3`). For an offline build with packaging tools already installed:

```sh
python3 -m pip wheel --no-build-isolation --no-deps --wheel-dir /tmp/living-world-wheels .
```

Install the resulting wheel in your environment with `pip install --no-index
--no-deps /path/to/the-wheel.whl`. Example scenarios and configuration remain in
the source tree; pass their paths explicitly when running the installed command
from another directory. No installer discovers game folders or edits profiles.

To update, keep your own scenario/configuration/report files outside the source
tree, extract a fresh release, and repeat installation in the same virtual
environment. No automatic migration is needed: state is session-only and schema
version 1 is checked explicitly. Unsupported input versions fail before output.

Version 0.2 preserves the v1 manual-scenario commands and adds a separate v2
`world` command. A 0.1-to-0.2 package upgrade uses the same installation flow;
there is no native save or NPC-state migration. Standalone SQLite journals use
their own schema v1 and refuse unknown schemas instead of modifying them.

Uninstall with `.venv/bin/python -m pip uninstall leonida-living-world`, or remove
the disposable virtual environment. Direct-source use needs no uninstall: remove
only the extracted project folder. Separately saved JSON reports and user files
are yours; uninstall does not remove them. No native game files or saves are
created or altered.
