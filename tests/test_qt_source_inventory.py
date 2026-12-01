"""The shipped-source inventory excludes local tools and pending deletions."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from scripts.generate_desktop_licenses import render_flatpak_qt_inventory


@unittest.skipUnless(
    sys.platform.startswith("linux"), "Flatpak inventory uses Linux wheels"
)
class QtSourceInventoryTests(unittest.TestCase):
    def test_inventory_uses_live_tracked_sources_only(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            src = root / "src"
            src.mkdir()
            subprocess.run(["git", "init", "--quiet"], cwd=root, check=True)
            for name, module in (
                ("app", "QtCore"),
                ("old[1]", "QtSvg"),
                ("local", "QtGui"),
            ):
                (src / f"{name}.py").write_text(
                    f"import PySide6.{module}\n", encoding="utf-8"
                )
            subprocess.run(
                [
                    "git",
                    "--literal-pathspecs",
                    "add",
                    "--",
                    "src/app.py",
                    "src/old[1].py",
                ],
                cwd=root,
                check=True,
            )
            (src / "old[1].py").unlink()
            inventory = json.loads(render_flatpak_qt_inventory(project_root=root))
            self.assertEqual(inventory["direct_source_imports"], ["QtCore"])
