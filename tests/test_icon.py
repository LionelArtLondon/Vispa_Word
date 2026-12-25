"""Windows icon sizes for Vispa Word."""

from __future__ import annotations

import struct
import unittest
from pathlib import Path

from vispa_word.paths import icon_path, project_root


class IconTests(unittest.TestCase):
    def test_ico_contains_usual_windows_sizes(self) -> None:
        path = project_root() / "assets" / "icons" / "vispa_word.ico"
        self.assertTrue(path.is_file())
        data = path.read_bytes()
        reserved, kind, count = struct.unpack_from("<HHH", data, 0)
        self.assertEqual(reserved, 0)
        self.assertEqual(kind, 1)
        sizes = []
        for index in range(count):
            width, height = struct.unpack_from("<BB", data, 6 + index * 16)
            sizes.append((256 if width == 0 else width, 256 if height == 0 else height))
        self.assertEqual(
            sizes,
            [(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)],
        )
        self.assertEqual(icon_path(), path)


if __name__ == "__main__":
    unittest.main()
