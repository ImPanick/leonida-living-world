from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile

from tools.public_archive import PRIVATE_SENTINEL, ROOT, entries, export, validate_entry


@unittest.skipUnless(shutil.which("git"), "Git is required for source-release guard tests")
class SourceGuardTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.repo = self.base / "repo"
        self.repo.mkdir()
        self.git("init", "-b", "main")
        (self.repo / ".gitignore").write_text(".development/\n*.zip\n")
        (self.repo / "README.md").write_text("Public synthetic source\n")
        self.git("add", ".gitignore", "README.md")
        self.commit()

    def git(self, *args, check=True):
        return subprocess.run(["git", "-C", str(self.repo), *args], check=check,
                              capture_output=True, text=True)

    def commit(self):
        self.git("-c", "user.name=Test", "-c", "user.email=test@invalid.example", "commit", "-m", "source")

    def test_ignored_private_documents_never_enter_public_zip(self):
        private = self.repo / ".development"
        private.mkdir()
        (private / "canary.md").write_bytes(PRIVATE_SENTINEL + b"\nprivate contents")
        output = self.base / "source.zip"
        self.assertEqual(export(output, self.repo), 2)
        with zipfile.ZipFile(output) as archive:
            self.assertEqual(archive.namelist(), ["leonida-living-world/.gitignore", "leonida-living-world/README.md"])
            self.assertEqual(archive.read("leonida-living-world/README.md"), (self.repo / "README.md").read_bytes())
            self.assertTrue(all(PRIVATE_SENTINEL not in archive.read(n) for n in archive.namelist()))

    def test_force_added_private_file_is_rejected_in_index(self):
        private = self.repo / ".development"
        private.mkdir()
        (private / "canary.md").write_text("even without a marker")
        self.git("add", "-f", ".development/canary.md")
        with self.assertRaisesRegex(ValueError, "allowlist"):
            entries(index=True, root=self.repo)
        with self.assertRaises(ValueError):
            export(self.base / "source.zip", self.repo)
        self.assertFalse((self.base / "source.zip").exists())

    def test_renamed_private_marker_is_rejected_in_public_path(self):
        (self.repo / "README.md").write_bytes(PRIVATE_SENTINEL)
        self.git("add", "README.md")
        with self.assertRaisesRegex(ValueError, "marker"):
            entries(index=True, root=self.repo)

    def test_actual_precommit_hook_rejects_force_add(self):
        (self.repo / "tools").mkdir()
        (self.repo / ".githooks").mkdir()
        shutil.copy2(ROOT / "tools/public_archive.py", self.repo / "tools/public_archive.py")
        shutil.copy2(ROOT / ".githooks/pre-commit", self.repo / ".githooks/pre-commit")
        (self.repo / ".githooks/pre-commit").chmod(0o755)
        self.git("config", "core.hooksPath", ".githooks")
        self.git("add", "tools", ".githooks")
        self.commit()
        private = self.repo / ".development"
        private.mkdir()
        (private / "canary.md").write_bytes(PRIVATE_SENTINEL)
        self.git("add", "-f", ".development/canary.md")
        result = self.git("-c", "user.name=Test", "-c", "user.email=test@invalid.example",
                          "commit", "-m", "must fail", check=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Public source guard", result.stderr)
        self.assertNotIn(".development", self.git("ls-tree", "-r", "--name-only", "HEAD").stdout)

    def test_dirty_or_untracked_public_source_blocks_export(self):
        (self.repo / "README.md").write_text("unreviewed edit")
        with self.assertRaisesRegex(ValueError, "commit"):
            export(self.base / "source.zip", self.repo)
        self.git("checkout", "--", "README.md")
        (self.repo / "unknown.txt").write_text("not reviewed")
        with self.assertRaises(ValueError):
            export(self.base / "source.zip", self.repo)

    def test_reproducible_archive_and_exclusive_creation(self):
        first, second = self.base / "a.zip", self.base / "b.zip"
        export(first, self.repo)
        export(second, self.repo)
        self.assertEqual(first.read_bytes(), second.read_bytes())
        with self.assertRaises(FileExistsError):
            export(first, self.repo)

    def test_archive_destination_must_be_external_zip(self):
        for destination in (self.repo / "source.zip", self.base / "source.tar"):
            with self.assertRaises(ValueError):
                export(destination, self.repo)

    def test_invalid_paths_modes_extensions_and_private_markers_are_rejected(self):
        for name, mode, content in (("../README.md", "100644", b"safe"),
                                    ("docs/.hidden.md", "100644", b"safe"),
                                    ("docs/a.private.md", "100644", b"safe"),
                                    ("examples/asset.png", "100644", b"safe"),
                                    ("leonida_living_world/link.py", "120000", b"safe"),
                                    ("tools/submodule.py", "160000", b"safe"),
                                    ("docs/innocent.md", "100644", PRIVATE_SENTINEL)):
            with self.subTest(name=name), self.assertRaises(ValueError):
                validate_entry(name, mode, content)

    def test_binary_and_game_or_loader_classes_cannot_be_disguised_as_source(self):
        for content in (b'MZbinary',b'\x7fELFpayload',b'PK\x03\x04zip',b'RPFgame',b'bad\0text',b'\xff'):
            with self.subTest(content=content),self.assertRaises(ValueError):
                validate_entry('docs/renamed.md','100644',content)
        for name in ('native/ViceHook.dll','native/LeonidaLivingWorld.asi','native/ViceHook.lib','examples/game.rpf','examples/game.ytd'):
            with self.subTest(name=name),self.assertRaises(ValueError):
                validate_entry(name,'100644',b'not allowed')

    def test_only_reviewed_ci_workflow_path_is_allowed(self):
        validate_entry(".github/workflows/ci.yml", "100644", b"name: Standalone checks\n")
        for path in (".github/workflows/private.yml", ".github/notes.md", "docs/settings.yml"):
            with self.assertRaises(ValueError):
                validate_entry(path, "100644", b"local data")

    def test_reviewed_svg_assets_are_passive_and_self_contained(self):
        svg = b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10"><rect width="10" height="10"/></svg>'
        validate_entry("assets/banner.svg", "100644", svg)
        for path in ("assets/unreviewed.svg", "docs/banner.svg", "assets/banner.png"):
            with self.assertRaises(ValueError):
                validate_entry(path, "100644", svg)
        for payload in (
            b'<script>alert(1)</script>', b'<image href="data:image/png;base64,AAAA"/>',
            b'<use href="https://example.invalid/remote.svg#item"/>', b'<g onload="alert(1)"/>',
            b'<style>@font-face{src:url(https://example.invalid/font)}</style>',
            b'<foreignObject/>', b'<rect fill="url(https://example.invalid/image)"/>',
            b'<g xml:base="https://example.invalid/"/>',
            b'<rect style="fill:red"/>', b'<use href="#missing"/>'):
            with self.subTest(payload=payload), self.assertRaises(ValueError):
                validate_entry("assets/banner.svg", "100644", b'<svg xmlns="http://www.w3.org/2000/svg">' + payload + b'</svg>')
        for payload in (b'<!DOCTYPE svg><svg/>', b'<?xml-stylesheet href="https://example.invalid"?><svg/>', b'<svg'):
            with self.assertRaises(ValueError):
                validate_entry("assets/banner.svg", "100644", payload)
        for name in ("banner.svg", "status-build.svg", "status-checks.svg", "status-runtime.svg", "status-hook.svg"):
            validate_entry("assets/" + name, "100644", (ROOT / "assets" / name).read_bytes())


if __name__ == "__main__":
    unittest.main()
