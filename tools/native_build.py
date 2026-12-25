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
    "IS_PED_RAGDOLL": 1, "IS_PED_FATALLY_INJURED": 1, "IS_ANY_SPEECH_PLAYING": 1,
}
ENCOUNTER_REQUIRED = {"TASK_STAND_STILL": 2, "GET_CLOCK_HOURS": 0, "GET_RAIN_LEVEL": 0}
SDK_FILES = ("inc/main.h", "inc/types.h", "inc/nativecaller.h", "inc/natives.h", "lib/ViceHook.lib")
SDK_HASHES = {
    "inc/main.h": "957fd6f9ba1f3db56fcd5af2c271bcc971f72b6e975b332a3f7651b9b2f25f7c",
    "inc/types.h": "4844da41634fcd145481ebfe0f2f6f897fc079dc40ba60f018e6619685cf01cb",
    "inc/nativecaller.h": "431a5ca7898dca8ecf1f62fec8958b78eb2e9825e93a648e83f7ad59682ba127",
    "inc/natives.h": "7cb57b583bf8d7346476a1cd98f61e49595a4bf7eda73603591cfb7223a8ef43",
    "lib/ViceHook.lib": "6e1296a9ffb4924fbde77ce2dc03481175a2199ca9bda07979dbc77e825b2fa5",
}
SDK_PROFILES = {
    "0.16.0": {"commit": SDK_COMMIT, "sha256": SDK_SHA256, "hashes": SDK_HASHES},
    "0.31.0": {
        "commit": "60c0211c291f393e3c40af2499aa32ddd30b3dd2",
        "sha256": "f28c4b142b94ff1127463a40ebeed7840bb9ad4f5985aed4bb51d05098b0f367",
        "hashes": {
            "inc/main.h": "b29b10915aaabff2786094eaa78a080d3d176178fcb637380188f498d7045938",
            "inc/types.h": SDK_HASHES["inc/types.h"], "inc/nativecaller.h": SDK_HASHES["inc/nativecaller.h"],
            "inc/natives.h": "de9a23ed01af2d6b0acb251f27ad79a8c18f85e86be7433a22326a648ded210d",
            "lib/ViceHook.lib": "90ffa89569615ee053e7615ccc0a7480800571db4966adb6e1533141d445f1d8",
        },
    },
}
SDK_NOTICE_HASHES = {"0.16.0": "d7c9fa987dd966a733e467674b641e2052a60bc420bbb6d83ef351db21b923f4",
                     "0.31.0": "db34ca3392a3c2b0a0b2cdb603c8b63a2efac6a4442e37ba695ea9f3a5bfbf4e"}
SDK_LICENSE_HASH = "60427ca4ff6796cbc6cb620ceeca02187f6f4e9db3e92bda7119c59fe9a84201"


def verify_sdk_legal(sdk, version):
    for name,digest in {"LICENSE": SDK_LICENSE_HASH, "NOTICE.md": SDK_NOTICE_HASHES[version]}.items():
        content=(sdk / name).read_bytes().replace(b"\r\n",b"\n")
        if hashlib.sha256(content).hexdigest()!=digest:
            raise ValueError("external SDK license/notice differs from the reviewed tag: " + name)


def command(args, env=None):
    subprocess.run(list(map(str, args)), cwd=ROOT, check=True, env=env)


def fetch(destination, version=VERSION):
    """Extract only the public SDK, never a runtime or game binary."""
    if destination.exists():
        raise ValueError("SDK destination already exists; choose an empty path")
    pinned=SDK_PROFILES[version]
    url=f"https://github.com/0x000NULL/vicehook/releases/download/v{version}/ViceHook-{version}-windows-x64.zip"
    with urllib.request.urlopen(url, timeout=60) as response:
        data = response.read(32 * 1024 * 1024 + 1)
    if len(data) > 32 * 1024 * 1024 or hashlib.sha256(data).hexdigest() != pinned["sha256"]:
        raise ValueError("SDK release size or SHA-256 mismatch")
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        selected = {}
        for relative in SDK_FILES:
            source="SDK/"+relative
            if source not in archive.namelist():
                raise ValueError("SDK release layout differs from the pinned version")
            selected[relative] = archive.read(source)
        for license_name in ("LICENSE", "NOTICE.md"):
            selected[license_name] = archive.read(license_name)
    for name,digest in pinned["hashes"].items():
        if hashlib.sha256(selected[name]).hexdigest()!=digest:
            raise ValueError("SDK extracted file differs from the pin: "+name)
    destination.mkdir(parents=True)
    for relative, content in selected.items():
        target = destination / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)
    (destination / "living-world-sdk.json").write_text(json.dumps({
        "version": version, "commit": pinned["commit"], "release_sha256": pinned["sha256"],
        "files": {name: hashlib.sha256(content).hexdigest() for name, content in selected.items()},
    }, indent=2) + "\n")
    print("Fetched verified public SDK headers/import library only")


def generate(sdk, output, version=VERSION):
    verify_sdk_legal(sdk,version)
    for name, digest in SDK_PROFILES[version]["hashes"].items():
        if hashlib.sha256((sdk / name).read_bytes()).hexdigest() != digest:
            raise ValueError("external SDK differs from the pinned release: " + name)
    source = (sdk / "inc/natives.h").read_text()
    bindings = {}
    for name, arity in (REQUIRED | ENCOUNTER_REQUIRED).items():
        pattern = r"static inline [\w:*]+ " + name + r"\(([^)]*)\)\s*\{[^\n]*?vh::invoke<[^>]+>\((0x[0-9A-Fa-f]+)ull"
        matches = re.findall(pattern, source)
        if len(matches) != 1:
            raise ValueError("missing or ambiguous public SDK binding: " + name)
        arguments, native_id = matches[0]
        if (0 if not arguments.strip() else len(arguments.split(","))) != arity:
            raise ValueError("SDK signature changed: " + name)
        bindings[name] = native_id
    output.mkdir(parents=True, exist_ok=True)
    header = "// Generated from an external ViceHook SDK; build output only.\n#pragma once\n#include <cstdint>\n"
    header += "struct LivingWorldBinding { const char* name; std::uint64_t id; };\n"
    for array, names in (("living_world_required_natives", REQUIRED), ("living_world_encounter_natives", ENCOUNTER_REQUIRED)):
        header += "inline constexpr LivingWorldBinding " + array + "[] = {\n"
        header += "".join('    {"' + name + '",' + bindings[name] + 'ull},\n' for name in names) + "};\n"
    (output / "sdk_bindings.hpp").write_text(header)
    return output


def policy_test(output, compiler):
    output.mkdir(parents=True, exist_ok=True)
    for suite in ("social", "encounters"):
        executable = output / (suite + "-fixtures")
        command([compiler, "-std=c++17", "-Wall", "-Wextra", "-Werror", "-pedantic", "-I", ROOT / "native/include",
                 ROOT / ("native/tests/test_" + suite + ".cpp"), "-o", executable])
        command([executable])


def adapter_test(sdk, output, compiler, version=VERSION):
    generated = generate(sdk, output / "generated", version)
    for fixture_host in (False,True):
        executable = output / ("adapter-fixtures" if fixture_host else "production-gate-fixture")
        command([compiler, "-std=c++17", "-Wall", "-Wextra", "-Werror", "-Wno-unused-function",
             *(["-DLIVING_WORLD_FIXTURE_HOST=1"] if fixture_host else []),
             "-I", ROOT / "native/tests/host", "-I", ROOT / "native/include", "-I", generated,
             "-isystem", sdk / "inc", ROOT / "native/tests/test_adapter.cpp", "-o", executable])
        command([executable])


def build(sdk, output, zig, version=VERSION):
    compiler_version=subprocess.check_output([zig,"version"],text=True).strip()
    if compiler_version!="0.13.0":
        raise ValueError("compiler/runtime licensing profile requires Zig 0.13.0")
    source_paths=("native/src/plugin.cpp", "native/include/living_world.hpp", "native/include/encounters.hpp", "native/include/runtime_authorization.hpp")
    source_hashes={name:hashlib.sha256((ROOT / name).read_bytes()).hexdigest() for name in source_paths}
    generated = generate(sdk, output / "generated", version)
    artifact = output / "LeonidaLivingWorld.asi"
    command([zig, "c++", "-target", "x86_64-windows-gnu", "-std=c++17", "-O2", "-shared", "-static",
             "-I", ROOT / "native/include", "-I", generated, "-isystem", sdk / "inc",
             ROOT / "native/src/plugin.cpp", sdk / "lib/ViceHook.lib", "-o", artifact],
            env={**os.environ, "ZIG_GLOBAL_CACHE_DIR": str(output / "zig-cache")})
    binary = artifact.read_bytes()
    if any(hashlib.sha256((ROOT / name).read_bytes()).hexdigest()!=digest for name,digest in source_hashes.items()):
        raise ValueError("native source changed during compilation; output cannot be packaged")
    verify_sdk_legal(sdk,version)
    for name,digest in SDK_PROFILES[version]["hashes"].items():
        if hashlib.sha256((sdk / name).read_bytes()).hexdigest()!=digest:
            raise ValueError("external SDK changed during compilation; output cannot be packaged")
    pe = int.from_bytes(binary[0x3c:0x40], "little")
    if binary[:2] != b"MZ" or binary[pe:pe+6] != b"PE\0\0d\x86":
        raise ValueError("build did not produce a Windows x64 PE")
    report = {"sdk_version": version, "sdk_commit": SDK_PROFILES[version]["commit"],
              "artifact": artifact.name, "sha256": hashlib.sha256(binary).hexdigest(),
              "bytes": len(binary), "runtime_verified": False, "compiler_version": compiler_version,
              "offline_authorization_available": False, "fixture_provider": False,
              "source_sha256": source_hashes}
    (output / "build-report.json").write_text(json.dumps(report, indent=2) + "\n")
    try:
        from .native_distribution import LEGAL_PATHS, package
    except ImportError:
        from native_distribution import LEGAL_PATHS, package
    for name in LEGAL_PATHS:
        target=output / name
        target.parent.mkdir(parents=True,exist_ok=True)
        target.write_bytes((ROOT / name).read_bytes())
    print(json.dumps(report, indent=2))
    print(json.dumps(package(output),indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["fetch-sdk", "test", "build"])
    parser.add_argument("--sdk", type=Path)
    parser.add_argument("--sdk-version", choices=sorted(SDK_PROFILES), default=VERSION)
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
            fetch(args.sdk.resolve(), args.sdk_version)
        elif args.command == "test":
            policy_test(args.output.resolve(), args.compiler)
            if args.sdk:
                adapter_test(args.sdk.resolve(), args.output.resolve(), args.compiler, args.sdk_version)
        else:
            if not args.sdk:
                parser.error("build requires an external --sdk")
            build(args.sdk.resolve(), args.output.resolve(), str(Path(args.zig).resolve()) if "/" in args.zig else args.zig, args.sdk_version)
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        print(f"Native build: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
