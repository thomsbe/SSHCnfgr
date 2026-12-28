"""Erzeugt PNG- (256x256) und Multi-Resolution-ICNS-Icons aus assets/sshcnfgr.svg.

Nutzt PySide6 (QtGui/QtSvg) und verpackt die gerenderten PNGs direkt als gueltige
macOS-ICNS-Datei (PNG-in-ICNS) ohne zusaetzliche externe Tools.
"""

from __future__ import annotations

import argparse
import os
import struct
import sys
from pathlib import Path

# Standard-Aufloesungen fuer macOS-ICNS (OSType -> Pixelgroesse, inkl. Retina @2x)
ICNS_PNG_TYPES: tuple[tuple[bytes, int], ...] = (
    (b"icp4", 16),  # 16x16
    (b"icp5", 32),  # 32x32
    (b"icp6", 64),  # 64x64
    (b"ic07", 128),  # 128x128
    (b"ic08", 256),  # 256x256
    (b"ic09", 512),  # 512x512
    (b"ic10", 1024),  # 512x512@2x
    (b"ic11", 32),  # 16x16@2x
    (b"ic12", 64),  # 32x32@2x
    (b"ic13", 256),  # 128x128@2x
    (b"ic14", 512),  # 256x256@2x
)


def _render_png_bytes(svg_path: Path, size: int) -> bytes:
    from PySide6.QtCore import QBuffer, QIODevice
    from PySide6.QtGui import QIcon

    icon = QIcon(str(svg_path))
    if icon.isNull():
        raise RuntimeError(f"SVG-Icon konnte nicht geladen werden: {svg_path}")

    pixmap = icon.pixmap(size, size)
    if pixmap.isNull():
        raise RuntimeError(f"Pixmap ({size}x{size}) konnte nicht gerendert werden: {svg_path}")

    buf = QBuffer()
    if not buf.open(QIODevice.OpenModeFlag.WriteOnly):
        raise RuntimeError("QBuffer konnte nicht zum Schreiben geoeffnet werden")
    if not pixmap.save(buf, "PNG"):
        raise RuntimeError(f"PNG-Export fehlgeschlagen fuer Groesse {size}x{size}")
    return bytes(buf.data())


def _pack_icns(png_by_size: dict[int, bytes]) -> bytes:
    """Verpackt gerenderte PNGs als gueltige macOS-ICNS-Datei (PNG-in-ICNS)."""
    chunks: list[bytes] = []
    for ostype, size in ICNS_PNG_TYPES:
        png_data = png_by_size[size]
        chunk_len = 8 + len(png_data)
        chunks.append(struct.pack(">4sI", ostype, chunk_len) + png_data)
    body = b"".join(chunks)
    return struct.pack(">4sI", b"icns", 8 + len(body)) + body


def generate_icons(svg_path: Path, out_dir: Path) -> tuple[Path, Path]:
    """Rendert sshcnfgr.png (256x256) und sshcnfgr.icns (16..1024px) nach out_dir."""
    if not svg_path.exists():
        raise FileNotFoundError(f"SVG-Datei nicht gefunden: {svg_path}")

    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance()
    if app is None:
        app = QApplication([])

    out_dir.mkdir(parents=True, exist_ok=True)
    unique_sizes = sorted({size for _, size in ICNS_PNG_TYPES})
    png_by_size: dict[int, bytes] = {
        size: _render_png_bytes(svg_path, size) for size in unique_sizes
    }

    png_path = out_dir / "sshcnfgr.png"
    png_path.write_bytes(png_by_size[256])

    icns_path = out_dir / "sshcnfgr.icns"
    icns_path.write_bytes(_pack_icns(png_by_size))

    return png_path, icns_path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Erzeugt PNG- und ICNS-Icons aus sshcnfgr.svg")
    parser.add_argument("--svg", type=Path, required=True, help="Pfad zur Quell-SVG-Datei")
    parser.add_argument("--out-dir", type=Path, required=True, help="Zielverzeichnis")
    args = parser.parse_args(argv)

    png_path, icns_path = generate_icons(args.svg, args.out_dir)
    print(
        f"Icons erzeugt: {png_path} ({png_path.stat().st_size} B), "
        f"{icns_path} ({icns_path.stat().st_size} B)"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
