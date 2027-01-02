from __future__ import annotations

import importlib.util
import struct
import sys
import tempfile
import unittest
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
HAS_PYSIDE6 = importlib.util.find_spec("PySide6") is not None


def _load_module(name: str, rel_path: str):
    module_path = ROOT_DIR / rel_path
    spec = importlib.util.spec_from_file_location(name, module_path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


class WingetManifestTests(unittest.TestCase):
    def test_generate_winget_manifests_writes_all_expected_files(self) -> None:
        mod = _load_module("winget_manifest_gen", "packaging/winget/generate_manifest.py")
        sha = "a" * 64

        with tempfile.TemporaryDirectory() as tmp_dir:
            out_dir = Path(tmp_dir) / "1.0.0"
            written = mod.generate_winget_manifests(version="v1.0.0", sha256=sha, out_dir=out_dir)

            names = {p.name for p in written}
            self.assertEqual(
                names,
                {
                    "ThomsBe.SSHCnfgr.yaml",
                    "ThomsBe.SSHCnfgr.installer.yaml",
                    "ThomsBe.SSHCnfgr.locale.en-US.yaml",
                    "ThomsBe.SSHCnfgr.locale.de-DE.yaml",
                },
            )
            installer_yaml = (out_dir / "ThomsBe.SSHCnfgr.installer.yaml").read_text(
                encoding="utf-8"
            )
            self.assertIn("PackageVersion: 1.0.0", installer_yaml)
            self.assertIn("InstallerType: inno", installer_yaml)
            self.assertIn(f"InstallerSha256: {sha.upper()}", installer_yaml)
            self.assertIn("SSHCnfgr-1.0.0-x64-setup.exe", installer_yaml)

            for manifest_path in written:
                text = manifest_path.read_text(encoding="utf-8")
                self.assertIn("ManifestVersion: 1.28.0", text)
                self.assertIn("1.28.0.schema.json", text)

            en_locale = (out_dir / "ThomsBe.SSHCnfgr.locale.en-US.yaml").read_text(encoding="utf-8")
            de_locale = (out_dir / "ThomsBe.SSHCnfgr.locale.de-DE.yaml").read_text(encoding="utf-8")
            self.assertIn(
                "PrivacyUrl: https://github.com/thomsbe/SSHCnfgr/blob/main/PRIVACY.md",
                en_locale,
            )
            self.assertIn(
                "PrivacyUrl: https://github.com/thomsbe/SSHCnfgr/blob/main/doc/PRIVACY.de.md",
                de_locale,
            )

    def test_generate_winget_manifests_rejects_invalid_sha256(self) -> None:
        mod = _load_module("winget_manifest_gen", "packaging/winget/generate_manifest.py")
        with tempfile.TemporaryDirectory() as tmp_dir:
            with self.assertRaises(ValueError):
                mod.generate_winget_manifests(
                    version="1.0.0",
                    sha256="too-short",
                    out_dir=Path(tmp_dir),
                )


@unittest.skipUnless(HAS_PYSIDE6, "PySide6-Essentials nicht installiert")
class WindowsIconGeneratorTests(unittest.TestCase):
    def test_generate_icons_produces_valid_png_and_multi_res_ico(self) -> None:
        mod = _load_module("win_icon_gen", "packaging/windows/generate_icons.py")
        svg_path = ROOT_DIR / "src" / "sshcnfgr" / "assets" / "sshcnfgr.svg"

        with tempfile.TemporaryDirectory() as tmp_dir:
            png_path, ico_path = mod.generate_icons(svg_path, Path(tmp_dir))

            png_bytes = png_path.read_bytes()
            self.assertTrue(png_bytes.startswith(b"\x89PNG\r\n\x1a\n"))

            ico_bytes = ico_path.read_bytes()
            reserved, ico_type, count = struct.unpack("<HHH", ico_bytes[:6])
            self.assertEqual((reserved, ico_type, count), (0, 1, len(mod.ICO_SIZES)))


@unittest.skipUnless(HAS_PYSIDE6, "PySide6-Essentials nicht installiert")
class MacosIconGeneratorTests(unittest.TestCase):
    def test_generate_icons_produces_valid_png_and_icns(self) -> None:
        mod = _load_module("macos_icon_gen", "packaging/macos/generate_icons.py")
        svg_path = ROOT_DIR / "src" / "sshcnfgr" / "assets" / "sshcnfgr.svg"

        with tempfile.TemporaryDirectory() as tmp_dir:
            png_path, icns_path = mod.generate_icons(svg_path, Path(tmp_dir))

            png_bytes = png_path.read_bytes()
            self.assertTrue(png_bytes.startswith(b"\x89PNG\r\n\x1a\n"))

            icns_bytes = icns_path.read_bytes()
            magic, total_len = struct.unpack(">4sI", icns_bytes[:8])
            self.assertEqual(magic, b"icns")
            self.assertEqual(total_len, len(icns_bytes))

    def test_pack_icns_produces_all_expected_ostypes(self) -> None:
        mod = _load_module("macos_icon_gen", "packaging/macos/generate_icons.py")
        dummy_png = b"\x89PNG\r\n\x1a\n" + b"\x00" * 16
        png_by_size = {size: dummy_png for _, size in mod.ICNS_PNG_TYPES}

        icns_bytes = mod._pack_icns(png_by_size)
        magic, total_len = struct.unpack(">4sI", icns_bytes[:8])
        self.assertEqual(magic, b"icns")
        self.assertEqual(total_len, len(icns_bytes))

        # Alle erwarteten OSType-Chunks muessen enthalten sein
        found_types: list[bytes] = []
        offset = 8
        while offset < len(icns_bytes):
            ostype, chunk_len = struct.unpack(">4sI", icns_bytes[offset : offset + 8])
            found_types.append(ostype)
            offset += chunk_len
        self.assertEqual(found_types, [ostype for ostype, _ in mod.ICNS_PNG_TYPES])


if __name__ == "__main__":
    unittest.main()
