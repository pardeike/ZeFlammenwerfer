"""Bounded install and ZIP checks using disposable Mods directories only."""

import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

import package as workflow


class DeliveryTests(unittest.TestCase):
    def setUp(self):
        workspace = tempfile.TemporaryDirectory(prefix="zeflammenwerfer-check-")
        self.addCleanup(workspace.cleanup)
        self.mods = Path(workspace.name) / "Mods"
        self.mods.mkdir()
        self.destination = self.mods / workflow.NAME

    def install(self):
        with patch.object(workflow, "ensure_stopped"):
            workflow.deploy(str(self.mods))

    def test_install_and_update_keep_frozen_bytes_inode_mtime_and_matching_zip(self):
        self.install()
        frozen = workflow.legacy_baseline()
        before = {}
        for name in frozen:
            target = self.destination / name
            os.utime(target, ns=(1_600_000_000_000_000_000, 1_600_000_000_000_000_000))
            stat = target.stat()
            before[name] = target.read_bytes(), stat.st_ino, stat.st_mtime_ns
        (self.destination / "1.7/Assemblies/ZeFlammenwerfer.dll").write_bytes(b"previous 1.7 build")
        self.install()
        for name, expected in before.items():
            target = self.destination / name
            stat = target.stat()
            self.assertEqual((target.read_bytes(), stat.st_ino, stat.st_mtime_ns), expected)
        with ZipFile(self.mods / (workflow.NAME + ".zip")) as archive:
            self.assertEqual(
                {n.removeprefix(workflow.NAME + "/"): archive.read(n) for n in archive.namelist()},
                workflow.tree(self.destination),
            )
        companion = workflow.NAME + ".BridgeTools.dll"
        self.assertEqual(
            (self.mods.parent / "BridgeTools" / workflow.NAME / companion).read_bytes(),
            (workflow.ROOT / "artifacts/BridgeTools" / workflow.NAME / companion).read_bytes(),
        )

    def test_differing_local_legacy_and_extra_files_survive_while_zip_uses_baseline(self):
        self.install()
        local = {
            "1.4/Assemblies/ZeFlammenwerfer.pdb": b"local historical debug symbols",
            "1.6/Assemblies/ZeFlammenwerfer.dll": b"local historical DLL",
            "Defs/Weapon.xml": b"local shared definition",
            "Textures/Extra.png": b"local shared texture",
            "README.md": b"local documentation",
        }
        for name, data in local.items():
            target = self.destination / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
        before = workflow.preserved_files(self.destination)
        self.install()
        self.assertEqual(workflow.preserved_files(self.destination), before)
        with ZipFile(self.mods / (workflow.NAME + ".zip")) as archive:
            payload = {n.removeprefix(workflow.NAME + "/"): archive.read(n) for n in archive.namelist()}
        for name, data in workflow.legacy_baseline().items():
            self.assertEqual(payload[name], data)
        self.assertNotEqual(payload["1.6/Assemblies/ZeFlammenwerfer.dll"], local["1.6/Assemblies/ZeFlammenwerfer.dll"])
        self.assertNotIn("1.4/Assemblies/ZeFlammenwerfer.pdb", payload)
        self.assertNotIn("Textures/Extra.png", payload)
        self.assertEqual(
            {n: data for n, data in workflow.tree(self.destination).items() if n.startswith("1.7/")},
            {n: data for n, data in payload.items() if n.startswith("1.7/")},
        )

    def test_incomplete_legacy_payload_refuses_without_changes(self):
        self.install()
        for name in workflow.legacy_baseline():
            with self.subTest(name=name):
                target = self.destination / name
                original = target.read_bytes()
                target.unlink()
                before = workflow.tree(self.mods.parent)
                with self.assertRaisesRegex(ValueError, "legacy payload is incomplete"):
                    self.install()
                self.assertEqual(workflow.tree(self.mods.parent), before)
                target.write_bytes(original)

    def test_symlinked_destination_and_running_game_refuse_install(self):
        if os.name != "nt":
            target = self.mods.parent / "untouched"
            target.mkdir()
            self.destination.symlink_to(target, target_is_directory=True)
            with self.assertRaisesRegex(ValueError, "symlinked mod destination"):
                self.install()
            self.destination.unlink()
        with patch.object(workflow, "ensure_stopped", side_effect=ValueError("RimWorld is running")):
            with self.assertRaisesRegex(ValueError, "RimWorld is running"):
                workflow.deploy(str(self.mods))
        self.assertFalse(self.destination.exists())


if __name__ == "__main__":
    unittest.main()
