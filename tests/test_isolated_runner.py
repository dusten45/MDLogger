import json
import tempfile
import unittest
import uuid
from pathlib import Path
from unittest.mock import patch

from scripts import isolated_tests as runner


class OfflineGuardTests(unittest.TestCase):
    def test_unowned_or_unverified_destinations_are_refused(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            run = root / uuid.uuid4().hex
            for url in ("", "https://outside.invalid", "http://127.0.0.2:1234"):
                with self.assertRaises(RuntimeError):
                    runner.validate_environment(
                        run, {**runner.environment(run), "VITE_SUPABASE_URL": url}
                    )
            with patch.object(runner, "RUNS", root):
                run.mkdir()
                marker = run / "owner.json"
                marker.write_text("{}", encoding="ascii")
                with self.assertRaises(RuntimeError):
                    runner.recover()
                self.assertTrue(run.exists())
                marker.write_text(json.dumps(runner.manifest(run)), encoding="ascii")
                (run / "profile").mkdir()
                with patch("builtins.print"):
                    runner.recover()
                self.assertFalse(run.exists())
