"""Verify compiler downloads before extraction or execution."""

import hashlib
import io
import json
import os
import runpy
import stat
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

PREPARE = runpy.run_path(
    str(Path(__file__).resolve().parents[1] / "prepare_compiler.py")
)


class CompilerDownloadTests(unittest.TestCase):
    """Keep compiler installation pinned, safe and transactional."""

    def bundle(self, root, *, provenance_changes=None, extra=None):
        """Build a small archive with the same layout as the release bundles."""
        target = "x86_64-linux"
        pin = {
            "repository": "https://example.invalid/compiler.git",
            "commit": "fixture-commit",
            "cargo_lock_sha256": "cargo-pin",
            "pixi_lock_sha256": "pixi-pin",
        }
        provenance = {
            "repository": pin["repository"].removesuffix(".git"),
            "commit": pin["commit"],
            "target": target,
            "osdi": "0.5",
            "portable": True,
            "cargo_lock_sha256": pin["cargo_lock_sha256"],
            "pixi_lock_sha256": pin["pixi_lock_sha256"],
            **(provenance_changes or {}),
        }
        stem = f"openvaf-r-osdi05-{target}-{pin['commit']}"
        inner = io.BytesIO()
        with zipfile.ZipFile(inner, "w") as archive:
            binary = zipfile.ZipInfo(f"{stem}/bin/openvaf-r")
            binary.external_attr = (stat.S_IFREG | 0o755) << 16
            archive.writestr(binary, b"fixture executable")
            archive.writestr(f"{stem}/provenance.json", json.dumps(provenance))
            archive.writestr(f"{stem}/LICENSE", "fixture license")
            if extra:
                member = zipfile.ZipInfo(f"{stem}/{extra[0]}")
                member.external_attr = extra[1] << 16
                archive.writestr(member, b"unexpected")
        bundle = root / "bundle.zip"
        with zipfile.ZipFile(bundle, "w") as archive:
            archive.writestr(f"{stem}.zip", inner.getvalue())
        pin["artifacts"] = {
            target: {
                "url": "https://example.invalid/bundle.zip",
                "sha256": hashlib.sha256(bundle.read_bytes()).hexdigest(),
            }
        }
        return bundle, pin, target

    def test_installs_exact_tree_with_executable_mode(self):
        """Retain the binary permissions and associated license/provenance."""
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            archive, pin, target = self.bundle(root)
            output = root / "compiler"
            self.assertEqual(
                PREPARE["prepare"](output, pin, target, archive), output.resolve()
            )
            binary = output / "bin/openvaf-r"
            self.assertEqual(binary.read_bytes(), b"fixture executable")
            self.assertEqual((output / "LICENSE").read_text(), "fixture license")
            if os.name != "nt":
                self.assertEqual(binary.stat().st_mode & 0o777, 0o755)

    def test_checksum_rejects_before_extraction(self):
        """A corrupted download cannot reach extraction or leave an install."""
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            archive, pin, target = self.bundle(root)
            archive.write_bytes(archive.read_bytes() + b"corruption")
            output = root / "compiler"
            with mock.patch.dict(
                PREPARE["prepare"].__globals__, unpack=mock.Mock()
            ) as env:
                with self.assertRaisesRegex(ValueError, "checksum mismatch"):
                    PREPARE["prepare"](output, pin, target, archive)
                env["unpack"].assert_not_called()
            self.assertFalse(output.exists())

    def test_rejects_wrong_commit_or_platform(self):
        """A valid ZIP and checksum cannot substitute a different build."""
        for change in ({"commit": "other"}, {"target": "x86_64-windows"}):
            with (
                self.subTest(change=change),
                tempfile.TemporaryDirectory() as temporary,
            ):
                root = Path(temporary)
                archive, pin, target = self.bundle(root, provenance_changes=change)
                with self.assertRaisesRegex(ValueError, "provenance mismatch"):
                    PREPARE["prepare"](root / "compiler", pin, target, archive)
                self.assertFalse((root / "compiler").exists())

    def test_rejects_traversal_and_symlinks(self):
        """Archive entries cannot escape the staging tree or create symlinks."""
        for extra in (
            ("../../outside", stat.S_IFREG | 0o644),
            ("link", stat.S_IFLNK | 0o777),
        ):
            with self.subTest(extra=extra), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                archive, pin, target = self.bundle(root, extra=extra)
                with self.assertRaisesRegex(ValueError, "unsafe compiler archive"):
                    PREPARE["prepare"](root / "compiler", pin, target, archive)
                self.assertFalse((root / "compiler").exists())
                self.assertFalse((root / "outside").exists())

    def test_preserves_existing_installation(self):
        """Refuse to overwrite a compiler or unrelated destination contents."""
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            archive, pin, target = self.bundle(root)
            output = root / "compiler"
            output.mkdir()
            marker = output / "preserve"
            marker.write_text("existing")
            with self.assertRaisesRegex(ValueError, "already exists"):
                PREPARE["prepare"](output, pin, target, archive)
            self.assertEqual(marker.read_text(), "existing")
