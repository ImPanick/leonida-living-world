"""Allowlisted experimental project-plugin ZIP, with scoped legal records."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys
import zipfile

try:
    from .public_archive import LEGAL_FILES, ROOT
    from .native_build import SDK_PROFILES
except ImportError:
    from public_archive import LEGAL_FILES, ROOT
    from native_build import SDK_PROFILES

PLUGIN = "LeonidaLivingWorld.asi"
ARCHIVE = "LeonidaLivingWorld-experimental.zip"
LEGAL_PATHS = {"LICENSE", "NOTICE.md"} | LEGAL_FILES
PAYLOAD_PATHS = LEGAL_PATHS | {PLUGIN, "build-report.json"}
INVENTORY = {"original_project": "MIT", "ViceHook_SDK": "MIT", "NativeDB_bindings": "CC-BY-4.0",
             "LLVM_runtime": "Apache-2.0 WITH LLVM-exception and retained legacy notices",
             "Zig_runtime": "MIT", "MinGW_runtime": "ZPL-2.1 with upstream marked exceptions"}
NATIVE_SOURCES = {"native/src/plugin.cpp", "native/include/living_world.hpp",
                  "native/include/encounters.hpp", "native/include/runtime_authorization.hpp"}


def digest(content):
    return hashlib.sha256(content).hexdigest()


def validate_payload(files):
    if set(files) != PAYLOAD_PATHS:
        raise ValueError("native package differs from the exact project-plugin/legal allowlist")
    for path in LEGAL_PATHS:
        if files[path] != (ROOT / path).read_bytes():
            raise ValueError("missing or changed applicable legal record: " + path)
    binary = files[PLUGIN]
    pe = int.from_bytes(binary[0x3c:0x40], "little") if len(binary) >= 0x40 else 0
    if binary[:2] != b"MZ" or pe < 0x40 or binary[pe:pe+6] != b"PE\0\0d\x86":
        raise ValueError("only the built Windows x64 project plugin is permitted")
    report = json.loads(files["build-report.json"])
    if not isinstance(report,dict):
        raise ValueError("native build report must be an object")
    version = report.get("sdk_version")
    if (version not in SDK_PROFILES or report.get("sdk_commit") != SDK_PROFILES[version]["commit"] or
        report.get("artifact") != PLUGIN or report.get("sha256") != digest(binary) or
        report.get("bytes") != len(binary) or report.get("runtime_verified") is not False or
        report.get("offline_authorization_available") is not False or report.get("fixture_provider") is not False):
        raise ValueError("native build identity, safety status or plugin digest mismatch")
    sources = report.get("source_sha256", {})
    if set(sources) != NATIVE_SOURCES or any(sources[name] != digest((ROOT / name).read_bytes()) for name in sources):
        raise ValueError("native output does not match the reviewed original source")
    if report.get("compiler_version") != "0.13.0":
        raise ValueError("compiler/runtime licensing profile has not been reviewed")
    return report


def package(output: Path):
    if any((output / name).is_symlink() for name in PAYLOAD_PATHS):
        raise ValueError("native package cannot follow a symlink")
    files = {name: (output / name).read_bytes() for name in PAYLOAD_PATHS}
    report = validate_payload(files)
    manifest = {"schema_version": 1, "project": "Leonida Living World", "status": "experimental source build",
                "runtime_verified": False, "offline_authorization_available": False,
                "sdk_version": report["sdk_version"], "licenses": INVENTORY,
                "files": {name: digest(content) for name, content in sorted(files.items())}}
    files["PACKAGE.json"] = (json.dumps(manifest, sort_keys=True, indent=2) + "\n").encode()
    destination = output / ARCHIVE
    if destination.is_symlink():
        raise ValueError("native archive destination cannot be a symlink")
    with zipfile.ZipFile(destination, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name, content in sorted(files.items()):
            info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            info.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(info, content)
    return verify(destination)


def verify(path: Path):
    if path.stat().st_size > 16 * 1024 * 1024:
        raise ValueError("native distribution exceeds its bounded size")
    with zipfile.ZipFile(path) as archive:
        records = archive.infolist()
        names = [entry.filename for entry in records]
        if len(names) != len(set(names)) or set(names) != PAYLOAD_PATHS | {"PACKAGE.json"}:
            raise ValueError("extra, duplicate or missing native package member")
        if any(entry.file_size > 8 * 1024 * 1024 or entry.flag_bits & 1 or
               entry.external_attr >> 16 != 0o100644 for entry in records):
            raise ValueError("native package must contain bounded regular unencrypted files")
        if sum(entry.file_size for entry in records)>16 * 1024 * 1024:
            raise ValueError("native package expanded size exceeds its bound")
        files = {entry.filename: archive.read(entry) for entry in records}
    manifest = json.loads(files.pop("PACKAGE.json"))
    if not isinstance(manifest,dict):
        raise ValueError("native manifest must be an object")
    report = validate_payload(files)
    expected = {name: digest(content) for name, content in sorted(files.items())}
    if (manifest.get("schema_version") != 1 or manifest.get("files") != expected or
        manifest.get("licenses") != INVENTORY or manifest.get("sdk_version") != report["sdk_version"] or
        manifest.get("runtime_verified") is not False or manifest.get("offline_authorization_available") is not False):
        raise ValueError("native manifest/license inventory differs from reviewed output")
    return {"archive": path.name, "sha256": digest(path.read_bytes()), "files": sorted(names),
            "sdk_version": report["sdk_version"], "runtime_verified": False, "offline_authorization_available": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["verify"])
    parser.add_argument("archive", type=Path)
    args = parser.parse_args()
    try:
        print(json.dumps(verify(args.archive), sort_keys=True, indent=2))
    except (ValueError, OSError, zipfile.BadZipFile) as error:
        print("Native distribution: " + str(error), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
