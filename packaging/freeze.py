import struct
import sys
from pathlib import Path

from PySide6.QtCore import QByteArray, QBuffer, QIODevice, Qt
from PySide6.QtGui import QImage, QPainter


def write_icon(source, destination):
    image = QImage(str(source))
    if image.isNull():
        raise ValueError(f"Invalid icon source: {source}")
    sizes = (16, 24, 32, 48, 64, 128, 256)
    directory = bytearray()
    payload = bytearray()
    for size in sizes:
        icon = QImage(size, size, QImage.Format.Format_ARGB32)
        icon.fill(Qt.GlobalColor.transparent)
        scaled = image.scaled(size, size, Qt.AspectRatioMode.KeepAspectRatio,
                              Qt.TransformationMode.SmoothTransformation)
        painter = QPainter(icon)
        painter.drawImage((size - scaled.width()) // 2, (size - scaled.height()) // 2, scaled)
        painter.end()
        data = QByteArray()
        buffer = QBuffer(data)
        buffer.open(QIODevice.OpenModeFlag.WriteOnly)
        if not icon.save(buffer, "PNG"):
            raise ValueError("Unable to encode icon")
        offset = 6 + 16 * len(sizes) + len(payload)
        directory.extend(struct.pack("<BBBBHHII", size % 256, size % 256, 0, 0, 1, 32, data.size(), offset))
        payload.extend(bytes(data))
    destination.write_bytes(struct.pack("<HHH", 0, 1, len(sizes)) + directory + payload)


if __name__ == "__main__":
    directory = Path(__file__).resolve().parent
    sys.path.insert(0, str(directory / "tools"))
    from PyInstaller.__main__ import run

    destination, work = sys.argv[1:]
    write_icon(directory.parent / "app-icon.png", directory / "VideoCompare.ico")
    run(["--distpath", destination, "--workpath", work, str(directory / "VideoCompare.spec")])
