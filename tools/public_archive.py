"""Guard the public index and export only an audited committed source tree."""

from __future__ import annotations

import argparse
import io
import re
from pathlib import Path, PurePosixPath
import subprocess
import sys
import zipfile
from xml.etree import ElementTree


ROOT = Path(__file__).resolve().parents[1]
ROOT_FILES = {".gitignore", ".gitattributes", "README.md", "LICENSE", "NOTICE.md", "pyproject.toml", "MANIFEST.in"}
DIRECTORIES = {".githooks", "leonida_living_world", "tests", "docs", "examples", "configs", "tools", "native"}
WORKFLOWS = {".github/workflows/ci.yml"}
LEGAL_FILES = {"licenses/ViceHook-MIT.txt", "licenses/Zig-MIT.txt", "licenses/LLVM-libcxx.txt",
               "licenses/LLVM-libcxxabi.txt", "licenses/LLVM-libunwind.txt", "licenses/MinGW-w64.txt"}
SVG_ASSETS = {"assets/banner.svg", "assets/status-build.svg", "assets/status-checks.svg",
              "assets/status-runtime.svg", "assets/status-hook.svg"}
EXTENSIONS = {".py", ".md", ".json", ".toml", ".cpp", ".hpp", ".h"}
# Split so the guard itself does not contain a private-document sentinel.
PRIVATE_SENTINEL = b"LEONIDA_" + b"PRIVATE_DEVELOPMENT"


def validate_svg(content: bytes) -> None:
    """Only reviewed passive vector primitives and local fragment references."""
    if len(content) > 131072 or any(marker in content.upper() for marker in (b"<!DOCTYPE", b"<!ENTITY", b"<?")):
        raise ValueError("SVG must be small, passive and self-contained")
    try:
        root = ElementTree.fromstring(content)
    except ElementTree.ParseError as error:
        raise ValueError("invalid SVG source") from error
    namespace = "{http://www.w3.org/2000/svg}"
    allowed = {"svg", "defs", "linearGradient", "radialGradient", "stop", "clipPath", "g", "path",
               "rect", "circle", "ellipse", "line", "polyline", "polygon", "text", "tspan", "title", "desc", "use"}
    if root.tag != namespace + "svg":
        raise ValueError("asset must be an SVG document")
    identifiers = {node.attrib["id"] for node in root.iter() if "id" in node.attrib}
    for node in root.iter():
        if not node.tag.startswith(namespace) or node.tag[len(namespace):] not in allowed:
            raise ValueError("active or unsupported SVG element")
        for key, value in node.attrib.items():
            attribute = key.rsplit("}", 1)[-1].lower()
            if key.startswith("{") or attribute in {"base", "src"}:
                raise ValueError("SVG resource bases and namespaced attributes are not allowed")
            if attribute.startswith("on") or attribute == "style":
                raise ValueError("SVG scripts and inline CSS are not allowed")
            if attribute == "href" and (not value.startswith("#") or value[1:] not in identifiers):
                raise ValueError("SVG references must use an existing local fragment")
            for reference in re.findall(r"url\(\s*([^)]+)\)", value, re.IGNORECASE):
                reference = reference.strip(" \t\r\n\"'")
                if not reference.startswith("#") or reference[1:] not in identifiers:
                    raise ValueError("external SVG paint/resource reference")


def git(*args: str, root: Path = ROOT) -> bytes:
    return subprocess.check_output(["git", "-C", str(root), *args], stderr=subprocess.PIPE)


def validate_entry(name: str, mode: str, content: bytes) -> None:
    path = PurePosixPath(name)
    if path.is_absolute() or ".." in path.parts or "\\" in name:
        raise ValueError(f"unsafe source path: {name}")
    if mode not in {"100644", "100755"}:
        raise ValueError(f"symlinks and submodules cannot be exported: {name}")
    if name not in ROOT_FILES | WORKFLOWS | SVG_ASSETS | LEGAL_FILES:
        if len(path.parts) < 2 or path.parts[0] not in DIRECTORIES:
            raise ValueError(f"source path is outside public allowlist: {name}")
        if any(p.startswith(".") for p in path.parts[1:]) or ".private." in name.lower():
            raise ValueError(f"private or hidden source path: {name}")
        if name != ".githooks/pre-commit" and path.suffix not in EXTENSIONS:
            raise ValueError(f"source type is outside public allowlist: {name}")
        if path.suffix in {".h", ".hpp", ".cpp"} and path.parts[0] != "native":
            raise ValueError(f"native source must be in native/: {name}")
    if PRIVATE_SENTINEL in content:
        raise ValueError(f"private-document marker in public source: {name}")
    if content.startswith((b"MZ", b"\x7fELF", b"PK\x03\x04", b"RPF")) or b"\0" in content:
        raise ValueError(f"binary content is not public source: {name}")
    try:
        content.decode("utf-8")
    except UnicodeDecodeError as error:
        raise ValueError(f"public source must be UTF-8 text: {name}") from error
    if name in SVG_ASSETS:
        validate_svg(content)


def entries(*, index: bool, root: Path = ROOT) -> list[tuple[str, str, bytes]]:
    raw = git("ls-files", "--stage", "-z", root=root) if index else git("ls-tree", "-r", "-z", "HEAD", root=root)
    output = []
    for record in raw.split(b"\0"):
        if not record:
            continue
        header, path = record.split(b"\t", 1)
        parts = header.decode("ascii").split()
        if index:
            mode, oid, stage = parts
            if stage != "0":
                raise ValueError("resolve index conflicts before release")
        else:
            mode, kind, oid = parts
            if kind != "blob":
                raise ValueError("only source blobs may be exported")
        name = path.decode("utf-8")
        content = git("cat-file", "blob", oid, root=root)
        validate_entry(name, mode, content)
        output.append((name, mode, content))
    if not output:
        raise ValueError("public source is empty")
    return sorted(output)


def export(destination: Path, root: Path = ROOT) -> int:
    if root.resolve() in destination.resolve().parents:
        raise ValueError("write release archives outside the source tree")
    if destination.suffix != ".zip":
        raise ValueError("public source archive must use .zip")
    tree = entries(index=False, root=root)
    # Check the entire index too: a staged private file blocks release.
    entries(index=True, root=root)
    if git("status", "--porcelain", "--untracked-files=normal", root=root).strip():
        raise ValueError("commit the reviewed public changes before release")
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name, mode, content in tree:
            info = zipfile.ZipInfo(f"leonida-living-world/{name}", date_time=(1980, 1, 1, 0, 0, 0))
            info.create_system = 3
            info.external_attr = int(mode, 8) << 16
            info.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(info, content)
    with destination.open("xb") as stream:
        stream.write(buffer.getvalue())
    return len(tree)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["check-index", "export"])
    parser.add_argument("destination", nargs="?", type=Path)
    args = parser.parse_args()
    try:
        if args.command == "check-index":
            print(f"Public index checked: {len(entries(index=True))} files")
        elif args.destination:
            print(f"Public archive created: {export(args.destination)} files")
        else:
            parser.error("export requires a destination outside the repository")
    except (ValueError, OSError, subprocess.CalledProcessError) as error:
        print(f"Public source guard: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
