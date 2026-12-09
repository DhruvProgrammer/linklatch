from __future__ import annotations

import importlib
import unittest


class PackagingTests(unittest.TestCase):
    def test_main_module_is_importable(self) -> None:
        importlib.import_module("linklatch.__main__")


if __name__ == "__main__":
    unittest.main()
