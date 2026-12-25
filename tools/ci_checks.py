"""Offline source, simulation and package checks; never a game runtime check."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import venv
import zipfile

from public_archive import LEGAL_FILES, PRIVATE_SENTINEL, ROOT, entries, export, git, validate_entry


SECRET_PATTERNS = (
    re.compile(rb"gh[pousr]_[A-Za-z0-9]{30,}"),
    re.compile(rb"github_pat_[A-Za-z0-9_]{40,}"),
    re.compile(rb"AKIA[0-9A-Z]{16}"),
    re.compile(b"-----BEGIN " + rb"(?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----"),
)
LEGAL_FOOTER = ("> **Legal:** Independently developed, unofficial mod for authorized offline single-player use only. "
                "Original project code is [MIT-licensed](LICENSE). ViceHook is a separately installed prerequisite; "
                "no game files, proprietary assets, loaders or circumvention tools are distributed. "
                "Rockstar Games and Take-Two retain their respective rights; no affiliation or endorsement. "
                "See [NOTICE.md](NOTICE.md) for third-party attribution.")


def scan(content: bytes, location: str):
    if PRIVATE_SENTINEL in content or any(p.search(content) for p in SECRET_PATTERNS):
        raise ValueError(f"private document or credential-like value in {location}; content suppressed")


def run(command, *, cwd=ROOT, capture=False, environment=None, expected=0):
    env = dict(os.environ if environment is None else environment)
    env.pop("PYTHONPATH", None)
    env.update(PIP_NO_INDEX="1", PIP_DISABLE_PIP_VERSION_CHECK="1", PIP_NO_CACHE_DIR="1", PYTHONDONTWRITEBYTECODE="1")
    result = subprocess.run(list(map(str, command)), cwd=cwd, env=env, capture_output=True, text=True)
    if result.returncode != expected:
        # These commands contain no credentials or Git author addresses.
        raise RuntimeError(f"check failed ({result.returncode}): {command[0]}\n{result.stdout}\n{result.stderr}")
    if not capture:
        print(result.stdout, end="")
        print(result.stderr, end="", file=sys.stderr)
    return result.stdout


def audit():
    current = entries(index=True)
    seen = set()
    revisions = git("rev-list", "--all").decode().splitlines()
    for revision in revisions:
        identity = git("show", "-s", "--format=%an%n%ae%n%cn%n%ce", revision).decode().splitlines()
        if len(identity) != 4 or identity[0] != "ImPanick" or identity[2] != "ImPanick" or any(
                email != "171999063+ImPanick@users.noreply.github.com" for email in (identity[1], identity[3])):
            raise ValueError("public commit attribution is not the authorized handle/no-reply identity; values suppressed")
        records = git("ls-tree", "-r", "-z", revision).split(b"\0")
        for record in records:
            if not record:
                continue
            metadata, raw_name = record.split(b"\t", 1)
            mode, kind, oid = metadata.decode().split()
            if kind != "blob":
                raise ValueError("public history contains a non-source object")
            name = raw_name.decode()
            content = git("cat-file", "blob", oid)
            validate_entry(name, mode, content)
            if oid not in seen:
                scan(content, name)
                seen.add(oid)
        scan(git("show", "-s", "--format=%B", revision), "commit message")
        if b".development/" not in git("show", revision + ":.gitignore"):
            raise ValueError("private development ignore missing from public history")
    for name, _, content in current:
        scan(content, name)
    license_text = (ROOT / "LICENSE").read_text()
    if not license_text.startswith("MIT License\n") or "THE SOFTWARE IS PROVIDED" not in license_text:
        raise ValueError("standard MIT license missing")
    readme = (ROOT / "README.md").read_text().lower()
    headings = re.findall(r"^## (.+)$", readme, re.MULTILINE)
    if headings != ["what is it?", "what does it do?", "how to use it in the game?", "how to install it?"]:
        raise ValueError("README must retain the four concise player sections")
    if "experimental" not in readme or "runtime validation is pending" not in readme or len(readme.split()) > 450:
        raise ValueError("README must remain feature-focused and factual about unverified runtime status")
    if (ROOT / "README.md").read_text().count(LEGAL_FOOTER)!=1:
        raise ValueError("README must retain the concise standard legal footer")
    notice=(ROOT / "NOTICE.md").read_text()
    if any(term not in notice for term in ("v0.16.0/NOTICE.md", "v0.31.0/NOTICE.md", "Creative Commons Attribution 4.0", "505c54a", "import library")):
        raise ValueError("scoped SDK/NativeDB attribution is incomplete")
    if not (ROOT / "docs/RELEASE_POLICY.md").is_file() or any(not (ROOT / path).is_file() for path in LEGAL_FILES):
        raise ValueError("permanent release policy or applicable license records missing")
    workflow = (ROOT / ".github/workflows/ci.yml").read_text()
    uses = re.findall(r"uses:\s*(\S+)", workflow)
    if not uses or any(not re.fullmatch(r"actions/(checkout|setup-python)@[0-9a-f]{40}", action) for action in uses):
        raise ValueError("CI dependencies must use reviewed full commit pins")
    if "pull_request_target" in workflow or "persist-credentials: false" not in workflow:
        raise ValueError("unsafe workflow trigger or persisted checkout credentials")
    print(f"Audit passed: {len(revisions)} commits, {len(current)} public files, {len(seen)} unique blobs; no private notes or detected credentials")


def fixtures(root, executable=None, console=None):
    count = 0
    for fixture in sorted((root / "examples").rglob("*.json")):
        ambient = "world" in fixture.relative_to(root).parts
        command = [console] if console else [executable or sys.executable, "-m", "leonida_living_world"]
        command += ["world" if ambient else "compare", fixture, "--config",
                    root / ("configs/world.toml" if ambient else "configs/demo.toml"), "--check"]
        report = json.loads(run(command, cwd=root if not console else Path(console).parents[2], capture=True))
        if report["native_verified"] or report["expectation_failures"] or ambient and not report["conservation_passed"]:
            raise ValueError("synthetic fixture expectation or conservation failed")
        count += 1
    print(f"CLI fixtures passed: {count} (all standalone_synthetic)")


def tests(root=ROOT):
    run([sys.executable, "-m", "unittest", "discover", "-s", "tests", "-v"], cwd=root)
    fixtures(root)
    command = [sys.executable, "-m", "leonida_living_world", "world", "examples/world/robbery_secondary_and_return.json",
               "--config", "configs/world.toml", "--check"]
    reports = [run(command, cwd=root, capture=True, environment={**os.environ, "PYTHONHASHSEED": seed}) for seed in ("1", "934")]
    if reports[0] != reports[1]:
        raise ValueError("report bytes depend on interpreter hash seed")
    print("Cross-process deterministic report bytes verified")
    if shutil.which("g++"):
        run([sys.executable, root / "tools/native_build.py", "test"], cwd=root)
    else:
        print("Native C++ policy fixtures skipped: g++ unavailable")


def extracted():
    with tempfile.TemporaryDirectory(prefix="living-world-source-") as temporary:
        work = Path(temporary)
        archive_path = work / "source.zip"
        count = export(archive_path)
        tree = entries(index=False)
        with zipfile.ZipFile(archive_path) as archive:
            if archive.testzip() is not None:
                raise ValueError("public archive CRC check failed")
            expected = {"leonida-living-world/" + name for name, _, _ in tree}
            if set(archive.namelist()) != expected:
                raise ValueError("public archive contains unexpected paths")
            for name, _, content in tree:
                if archive.read("leonida-living-world/" + name) != content:
                    raise ValueError("archive bytes differ from committed source")
            archive.extractall(work / "extracted")
            for member in archive.infolist():
                (work / "extracted" / member.filename).chmod(member.external_attr >> 16 & 0o777)
        tests(work / "extracted/leonida-living-world")
        print(f"Clean extract passed: {count} public source files")


def package():
    import setuptools.build_meta

    public = {name: content for name, _, content in entries(index=True)}
    with tempfile.TemporaryDirectory(prefix="living-world-package-") as temporary:
        work = Path(temporary)
        wheelhouse = work / "wheelhouse"
        wheelhouse.mkdir()
        run([sys.executable, "-m", "pip", "wheel", "--no-index", "--no-build-isolation", "--no-deps",
             "--no-cache-dir", "--wheel-dir", wheelhouse, ROOT])
        distribution = work / "sdist"
        distribution.mkdir()
        # Build from this source tree; the build backend is the only build dependency.
        run([sys.executable, "-c", "import sys; import setuptools.build_meta as b; b.build_sdist(sys.argv[1])", distribution])
        wheel = next(wheelhouse.glob("*.whl"))
        with zipfile.ZipFile(wheel) as archive:
            for name in archive.namelist():
                if not (name.startswith("leonida_living_world/") or ".dist-info/" in name):
                    raise ValueError("unexpected wheel content")
                scan(archive.read(name), "wheel member " + name)
            expected_modules = {name for name in public if name.startswith("leonida_living_world/") and name.endswith(".py")}
            if {name for name in archive.namelist() if name.endswith(".py")} != expected_modules:
                raise ValueError("wheel contains unreviewed modules")
            for name in expected_modules:
                if archive.read(name) != public[name]:
                    raise ValueError("wheel module differs from source")
            for name in {"LICENSE","NOTICE.md"} | LEGAL_FILES:
                matches=[member for member in archive.namelist() if member.endswith(".dist-info/licenses/"+name)]
                if len(matches)!=1 or archive.read(matches[0])!=public[name]:
                    raise ValueError("wheel is missing a scoped legal record: "+name)
        with tarfile.open(next(distribution.glob("*.tar.gz"))) as archive:
            prefix = archive.getmembers()[0].name.split("/")[0]
            generated = {"PKG-INFO", "setup.cfg"} | {
                "leonida_living_world.egg-info/" + name for name in
                ("PKG-INFO", "SOURCES.txt", "dependency_links.txt", "entry_points.txt", "top_level.txt", "requires.txt", "not-zip-safe")}
            for member in archive.getmembers():
                if ".development" in Path(member.name).parts or member.name.endswith(".sqlite3"):
                    raise ValueError("private data in source distribution")
                if member.isfile():
                    if member.name.removeprefix(prefix + "/") not in public.keys() | generated:
                        raise ValueError("unreviewed file in source distribution")
                    scan(archive.extractfile(member).read(), "source package member " + member.name)
            for name, content in public.items():
                if archive.extractfile(prefix + "/" + name).read() != content:
                    raise ValueError("source distribution differs from reviewed public index")
        environment = work / "venv"
        venv.EnvBuilder(with_pip=True).create(environment)
        python = environment / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
        console = environment / ("Scripts/living-world.exe" if os.name == "nt" else "bin/living-world")
        run([python, "-m", "pip", "install", "--no-index", "--no-deps", wheel], cwd=work)
        location = run([python, "-c", "import leonida_living_world as m; print(m.__file__)"], cwd=work, capture=True).strip()
        if not Path(location).resolve().is_relative_to(environment.resolve()):
            raise ValueError("installed check imported checkout instead of isolated package")
        fixtures(ROOT, console=console)
        report = work / "field.json"
        sentinel = work / "unrelated.txt"
        sentinel.write_text("preserve unrelated data\n")
        run([console, "field-card", "--case", "stash", "--output", report], cwd=work)
        original = report.read_bytes()
        run([console, "field-card", "--case", "stash", "--output", report], cwd=work, capture=True, expected=2)
        if report.read_bytes() != original:
            raise ValueError("existing report overwritten")
        proof = """
from pathlib import Path
from leonida_living_world import Actor, Scene
from leonida_living_world.inventory import AtomicStash, Bag, Move, NativeUnavailable
s=AtomicStash('slot',[Bag('source','npc@1','stock',4,{'fictional_contraband':2}),Bag('stash','player@1','stash',4)],Path('kept.sqlite3'))
p=s.plan('op','enc',[Move('source','stash','fictional_contraband',1)],'loss')
scene=Scene('proof','slot'); actors=[Actor('npc@1','npc'),Actor('player@1','player',1000)]
s.register(p,scene,['npc@1','player@1'],1000,5000)
assert s.complete(p,scene,actors,1000)['status']=='committed'
s.close()
s=AtomicStash('slot',path=Path('kept.sqlite3'),reopen=True)
assert s.complete(p,scene,actors,2000)['duplicate']
assert s.snapshot()['operations']==1
assert s.snapshot()['bags']['stash']['items']['fictional_contraband']==1
assert NativeUnavailable().complete()['status']=='refused'
s.close()
"""
        run([python, "-c", proof], cwd=work)
        database = (work / "kept.sqlite3").read_bytes()
        run([python, "-m", "pip", "uninstall", "--yes", "leonida-living-world"], cwd=work)
        run([python, "-c", "import importlib.util; assert importlib.util.find_spec('leonida_living_world') is None"], cwd=work)
        if console.exists() or report.read_bytes() != original or (work / "kept.sqlite3").read_bytes() != database or sentinel.read_text() != "preserve unrelated data\n":
            raise ValueError("uninstall removed unrelated data or left console installed")
        print("Offline build, isolated install, console, atomic retry/reopen and uninstall passed")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["audit", "test", "extract", "package"])
    args = parser.parse_args()
    try:
        {"audit": audit, "test": tests, "extract": extracted, "package": package}[args.command]()
    except (ValueError, OSError, RuntimeError, subprocess.CalledProcessError) as error:
        print(f"CI check: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
