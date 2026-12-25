"""Packaging integrity fixtures use only a schematic PE header, never game code."""
from pathlib import Path
import json
import tempfile
import unittest
import zipfile

from tools.native_distribution import (ARCHIVE, LEGAL_PATHS, NATIVE_SOURCES, PAYLOAD_PATHS,
                                       PLUGIN, ROOT, digest, package, verify)
from tools.native_build import SDK_PROFILES


class NativePackageTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.output=Path(self.temp.name)
        binary=b'MZ'+bytes(58)+(64).to_bytes(4,'little')+b'PE\0\0d\x86fixture-only'
        (self.output/PLUGIN).write_bytes(binary)
        for name in LEGAL_PATHS:
            target=self.output/name;target.parent.mkdir(parents=True,exist_ok=True)
            target.write_bytes((ROOT/name).read_bytes())
        self.report={'sdk_version':'0.16.0','sdk_commit':SDK_PROFILES['0.16.0']['commit'],
                     'artifact':PLUGIN,'sha256':digest(binary),'bytes':len(binary),
                     'runtime_verified':False,'offline_authorization_available':False,'fixture_provider':False,
                     'compiler_version':'0.13.0',
                     'source_sha256':{name:digest((ROOT/name).read_bytes()) for name in NATIVE_SOURCES}}
        self.write_report()

    def write_report(self):
        (self.output/'build-report.json').write_text(json.dumps(self.report))

    def test_exact_allowlist_notices_and_repeatable_zip(self):
        (self.output/'ViceHook.dll').write_bytes(b'MZnot-for-distribution')
        first=package(self.output)
        contents=(self.output/ARCHIVE).read_bytes()
        self.assertEqual(set(first['files']),PAYLOAD_PATHS|{'PACKAGE.json'})
        self.assertEqual(first,package(self.output))
        self.assertEqual(contents,(self.output/ARCHIVE).read_bytes())
        self.assertFalse(first['runtime_verified'])
        self.assertFalse(first['offline_authorization_available'])

    def test_every_legal_record_is_required_and_must_match(self):
        for name in LEGAL_PATHS:
            with self.subTest(name=name):
                path=self.output/name;original=path.read_bytes();path.write_bytes(b'altered notice')
                with self.assertRaises(ValueError):package(self.output)
                path.write_bytes(original)

    def test_plugin_and_status_cannot_be_substituted(self):
        for field,value in [('runtime_verified',True),('fixture_provider',True),('offline_authorization_available',True),
                            ('compiler_version','unknown'),('artifact','ViceHook.dll'),('sha256','0'*64),('source_sha256',{})]:
            with self.subTest(field=field):
                previous=self.report[field];self.report[field]=value;self.write_report()
                with self.assertRaises(ValueError):package(self.output)
                self.report[field]=previous;self.write_report()
        (self.output/PLUGIN).write_bytes(b'not a compiled plugin')
        with self.assertRaises(ValueError):package(self.output)

    def test_archive_rejects_forbidden_extra_paths_and_nested_archives(self):
        for name in ('ViceHook.dll','ViceMenu.asi','runner.exe','SDK/inc/natives.h','SDK/lib/ViceHook.lib',
                     'game.rpf','assets/texture.ytd','nested.zip','../NOTICE.md','.development/notes.md'):
            with self.subTest(name=name):
                package(self.output)
                with zipfile.ZipFile(self.output/ARCHIVE,'a') as archive:archive.writestr(name,b'foreign')
                with self.assertRaises(ValueError):verify(self.output/ARCHIVE)

    def test_manifest_tamper_and_plugin_symlink_are_refused(self):
        package(self.output)
        path=self.output/ARCHIVE
        with zipfile.ZipFile(path) as archive:files={name:archive.read(name) for name in archive.namelist()}
        manifest=json.loads(files['PACKAGE.json']);manifest['licenses']={};files['PACKAGE.json']=json.dumps(manifest).encode()
        with zipfile.ZipFile(path,'w') as archive:
            for name,content in files.items():
                entry=zipfile.ZipInfo(name);entry.create_system=3;entry.external_attr=0o100644<<16;archive.writestr(entry,content)
        with self.assertRaises(ValueError):verify(path)
        original=self.output/'kept.bin';(self.output/PLUGIN).rename(original);(self.output/PLUGIN).symlink_to(original)
        with self.assertRaises(ValueError):package(self.output)
        (self.output/PLUGIN).unlink();original.rename(self.output/PLUGIN)
        path.unlink();sentinel=self.output/'kept_archive.txt';sentinel.write_bytes(b'preserve unrelated data')
        path.symlink_to(sentinel)
        with self.assertRaises(ValueError):package(self.output)
        self.assertEqual(sentinel.read_bytes(),b'preserve unrelated data')


if __name__=='__main__':unittest.main()
