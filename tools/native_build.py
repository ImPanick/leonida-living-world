"""Build and fixture-test the original add-on against an external pinned SDK."""
from __future__ import annotations

import argparse
import hashlib
import io
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import urllib.request
import zipfile

ROOT = Path(__file__).resolve().parents[1]
VERSION = "0.16.0"
SDK_COMMIT = "b0992801087c635fb814ad86db1603e0095e791e"
SDK_URL = "https://github.com/0x000NULL/vicehook/releases/download/v0.16.0/ViceHook-0.16.0-windows-x64.zip"
SDK_SHA256 = "4fa126e6b98758d00d206f69216d058ff5ecac5e9813737cae55c7c8803a2311"
REQUIRED = {
    "PLAYER_PED_ID": 0, "DOES_ENTITY_EXIST": 1, "GET_ENTITY_COORDS": 2,
    "IS_ENTITY_A_MISSION_ENTITY": 1, "IS_ENTITY_ON_SCREEN": 1, "IS_ENTITY_DEAD": 1,
    "GET_ENTITY_SPEED": 1, "IS_PED_A_PLAYER": 1, "IS_PED_HUMAN": 1,
    "IS_PED_STOPPED": 1, "IS_PED_IN_ANY_VEHICLE": 4, "IS_PED_FLEEING": 1,
    "IS_PED_USING_ANY_SCENARIO": 2, "IS_PED_IN_COMBAT": 2, "IS_PED_IN_MELEE_COMBAT": 1, "IS_PED_SHOOTING": 1,
    "GET_IS_LOADING_SCREEN_ACTIVE": 0, "IS_SCREEN_FADED_IN": 0,
    "TASK_TURN_PED_TO_FACE_COORD": 3,
}
SDK_FILES = ("inc/main.h", "inc/types.h", "inc/nativecaller.h", "inc/natives.h", "lib/ViceHook.lib")
SDK_HASHES = {
    "inc/main.h": "957fd6f9ba1f3db56fcd5af2c271bcc971f72b6e975b332a3f7651b9b2f25f7c",
    "inc/types.h": "4844da41634fcd145481ebfe0f2f6f897fc079dc40ba60f018e6619685cf01cb",
    "inc/nativecaller.h": "431a5ca7898dca8ecf1f62fec8958b78eb2e9825e93a648e83f7ad59682ba127",
    "inc/natives.h": "7cb57b583bf8d7346476a1cd98f61e49595a4bf7eda73603591cfb7223a8ef43",
    "lib/ViceHook.lib": "6e1296a9ffb4924fbde77ce2dc03481175a2199ca9bda07979dbc77e825b2fa5",
}


def command(args, env=None):
    subprocess.run(list(map(str, args)), cwd=ROOT, check=True, env=env)


def fetch(destination):
    """Extract only the public SDK, never a runtime or game binary."""
    if destination.exists():
        raise ValueError("SDK destination already exists; choose an empty path")
    with urllib.request.urlopen(SDK_URL, timeout=60) as response:
        data = response.read(32 * 1024 * 1024 + 1)
    if len(data) > 32 * 1024 * 1024 or hashlib.sha256(data).hexdigest() != SDK_SHA256:
        raise ValueError("SDK release size or SHA-256 mismatch")
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        selected = {}
        for relative in SDK_FILES:
            matches = [name for name in archive.namelist() if name.endswith("SDK/" + relative)]
            if len(matches) != 1:
                raise ValueError("SDK release layout differs from the pinned version")
            selected[relative] = archive.read(matches[0])
        prefix = matches[0].split("SDK/", 1)[0]
        for license_name in ("LICENSE", "NOTICE.md"):
            selected[license_name] = archive.read(prefix + license_name)
    destination.mkdir(parents=True)
    for relative, content in selected.items():
        target = destination / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)
    (destination / "living-world-sdk.json").write_text(json.dumps({
        "version": VERSION, "commit": SDK_COMMIT, "release_sha256": SDK_SHA256,
        "files": {name: hashlib.sha256(content).hexdigest() for name, content in selected.items()},
    }, indent=2) + "\n")
    print("Fetched verified public SDK headers/import library only")


def generate(sdk, output):
    for name, digest in SDK_HASHES.items():
        if hashlib.sha256((sdk / name).read_bytes()).hexdigest() != digest:
            raise ValueError("external SDK differs from the pinned release: " + name)
    source = (sdk / "inc/natives.h").read_text()
    bindings = []
    for name, arity in REQUIRED.items():
        pattern = r"static inline [\w:*]+ " + name + r"\(([^)]*)\)\s*\{[^\n]*?vh::invoke<[^>]+>\((0x[0-9A-Fa-f]+)ull"
        matches = re.findall(pattern, source)
        if len(matches) != 1:
            raise ValueError("missing or ambiguous public SDK binding: " + name)
        arguments, native_id = matches[0]
        if (0 if not arguments.strip() else len(arguments.split(","))) != arity:
            raise ValueError("SDK signature changed: " + name)
        bindings.append((name, native_id))
    output.mkdir(parents=True, exist_ok=True)
    header = "// Generated from an external ViceHook SDK; build output only.\n#pragma once\n#include <cstdint>\n"
    header += "struct LivingWorldBinding { const char* name; std::uint64_t id; };\n"
    header += "inline constexpr LivingWorldBinding living_world_required_natives[] = {\n"
    header += "".join('    {"' + name + '",' + native_id + 'ull},\n' for name, native_id in bindings) + "};\n"
    (output / "sdk_bindings.hpp").write_text(header)
    return output


def policy_test(output, compiler):
    output.mkdir(parents=True, exist_ok=True)
    executable = output / "social-fixtures"
    command([compiler, "-std=c++17", "-Wall", "-Wextra", "-Werror", "-pedantic", "-I", ROOT / "native/include",
             ROOT / "native/tests/test_social.cpp", "-o", executable])
    command([executable])


def adapter_test(sdk, output, compiler):
    generated = generate(sdk, output / "generated")
    executable = output / "adapter-fixtures"
    command([compiler, "-std=c++17", "-Wall", "-Wextra", "-Werror", "-Wno-unused-function",
             "-I", ROOT / "native/tests/host", "-I", ROOT / "native/include", "-I", generated,
             "-isystem", sdk / "inc", ROOT / "native/tests/test_adapter.cpp", "-o", executable])
    command([executable])


def build(sdk, output, zig):
    generated = generate(sdk, output / "generated")
    artifact = output / "LeonidaLivingWorld.asi"
    command([zig, "c++", "-target", "x86_64-windows-gnu", "-std=c++17", "-O2", "-shared", "-static",
             "-I", ROOT / "native/include", "-I", generated, "-isystem", sdk / "inc",
             ROOT / "native/src/plugin.cpp", sdk / "lib/ViceHook.lib", "-o", artifact],
            env={**os.environ, "ZIG_GLOBAL_CACHE_DIR": str(output / "zig-cache")})
    binary = artifact.read_bytes()
    pe = int.from_bytes(binary[0x3c:0x40], "little")
    if binary[:2] != b"MZ" or binary[pe:pe+6] != b"PE\0\0d\x86":
        raise ValueError("build did not produce a Windows x64 PE")
    report = {"sdk_version": VERSION, "sdk_commit": SDK_COMMIT,
              "artifact": artifact.name, "sha256": hashlib.sha256(binary).hexdigest(),
              "bytes": len(binary), "runtime_verified": False,
              "source_sha256": {name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest() for name in
                                ("native/src/plugin.cpp", "native/include/living_world.hpp")}}
    (output / "build-report.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["fetch-sdk", "test", "build"])
    parser.add_argument("--sdk", type=Path)
    parser.add_argument("--output", type=Path, default=ROOT / "build/native")
    parser.add_argument("--compiler", default=shutil.which("g++") or "g++")
    zig_package = importlib.util.find_spec("ziglang")
    default_zig = str(Path(zig_package.origin).parent / "zig") if zig_package else "zig"
    parser.add_argument("--zig", default=default_zig)
    args = parser.parse_args()
    try:
        if args.command == "fetch-sdk":
            if not args.sdk:
                parser.error("fetch-sdk requires --sdk pointing to an empty external or ignored directory")
            fetch(args.sdk.resolve())
        elif args.command == "test":
            policy_test(args.output.resolve(), args.compiler)
            if args.sdk:
                adapter_test(args.sdk.resolve(), args.output.resolve(), args.compiler)
        else:
            if not args.sdk:
                parser.error("build requires an external --sdk")
            build(args.sdk.resolve(), args.output.resolve(), str(Path(args.zig).resolve()) if "/" in args.zig else args.zig)
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        print(f"Native build: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
