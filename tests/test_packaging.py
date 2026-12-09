from __future__ import annotations

import importlib
import unittest
from pathlib import Path

import linklatch


class PackagingTests(unittest.TestCase):
    def test_version_is_exposed(self) -> None:
        self.assertRegex(linklatch.__version__, r"^\d+\.\d+\.\d+$")

    def test_py_typed_marker_is_shipped(self) -> None:
        marker = Path(linklatch.__file__).with_name("py.typed")
        self.assertTrue(marker.is_file())

    def test_main_module_is_importable(self) -> None:
        importlib.import_module("linklatch.__main__")


if __name__ == "__main__":
    unittest.main()
