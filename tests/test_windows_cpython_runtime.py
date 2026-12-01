"""The release gate trusts the checkout, not the frozen application's manifest."""

import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts.release import release_validation as release


class WindowsCPythonRuntimeTests(unittest.TestCase):
    manifest_path = Path("licenses/desktop/cpython-3.15.2/VENDOR-MANIFEST.json")

    @staticmethod
    def manifest_for(dll: bytes) -> bytes:
        return json.dumps(
            {
                "version": "3.15.2",
                "runtime_binary": {
                    "archive": "install_only_stripped",
                    "member": "python/python315.dll",
                    "path": "_internal/python315.dll",
                    "size": len(dll),
                    "sha256": hashlib.sha256(dll).hexdigest(),
                },
            }
        ).encode("ascii")

    def setUp(self) -> None:
        base = Path(self.enterContext(tempfile.TemporaryDirectory()))
        checkout = base / "checkout"
        self.payload = base / "payload"
        self.enterContext(patch.object(release, "PROJECT_ROOT", checkout))
        self.canonical = checkout / self.manifest_path
        self.shipped = self.payload / self.manifest_path
        self.dll = self.payload / "_internal/python315.dll"
        dll = b"test runtime"
        manifest = self.manifest_for(dll)
        for path, data in (
            (self.canonical, manifest),
            (self.shipped, manifest),
            (self.dll, dll),
        ):
            path.parent.mkdir(parents=True)
            path.write_bytes(data)
        (checkout / ".python-version").write_text("3.15.2\n", encoding="ascii")
        (checkout / "scripts").mkdir()
        (checkout / "scripts/desktop_license_policy.json").write_text(
            json.dumps(
                {
                    "components": [
                        {
                            "name": "CPython runtime and standard library",
                            "license_files": [
                                {
                                    "path": self.manifest_path.as_posix(),
                                    "sha256": hashlib.sha256(manifest).hexdigest(),
                                }
                            ],
                        }
                    ]
                }
            ),
            encoding="ascii",
        )

    def test_accepts_reviewed_runtime_and_manifest(self) -> None:
        release.verify_windows_cpython_runtime(self.payload)

    def test_full_payload_gate_rejects_same_size_dll_substitution(self) -> None:
        for name in release.WINDOWS_REQUIRED_FILES:
            path = self.payload / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.touch()
        self.dll.write_bytes(b"fake runtime")
        with self.assertRaisesRegex(release.ReleaseValidationError, r"python315\.dll"):
            release.verify_windows_payload(self.payload)

    def test_dll_must_exist_at_internal_path(self) -> None:
        self.dll.rename(self.payload / self.dll.name)
        with self.assertRaisesRegex(release.ReleaseValidationError, r"python315\.dll"):
            release.verify_windows_cpython_runtime(self.payload)

    def test_missing_manifest_is_rejected(self) -> None:
        self.shipped.unlink()
        with self.assertRaisesRegex(release.ReleaseValidationError, "VENDOR-MANIFEST"):
            release.verify_windows_cpython_runtime(self.payload)

    def test_self_consistent_replacements_are_not_trusted(self) -> None:
        self.dll.write_bytes(b"fake runtime")
        self.shipped.write_bytes(self.manifest_for(self.dll.read_bytes()))
        with self.assertRaisesRegex(release.ReleaseValidationError, "VENDOR-MANIFEST"):
            release.verify_windows_cpython_runtime(self.payload)

    def test_unpinned_checkout_manifest_is_rejected(self) -> None:
        self.dll.write_bytes(b"fake runtime")
        self.canonical.write_bytes(self.manifest_for(self.dll.read_bytes()))
        self.shipped.write_bytes(self.canonical.read_bytes())
        with self.assertRaisesRegex(release.ReleaseValidationError, "Unpinned"):
            release.verify_windows_cpython_runtime(self.payload)
