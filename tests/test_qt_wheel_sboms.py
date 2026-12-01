"""The publisher's build documents are wheel- and platform-specific originals."""

from __future__ import annotations

import base64
import copy
import csv
import hashlib
import importlib.metadata
import json
import shutil
import tempfile
import unittest
import zipfile
from pathlib import Path

from scripts import generate_desktop_licenses as generator
from scripts import qt_wheel_sboms as sboms
from scripts import verify_flatpak_license_payload as flatpak
from scripts.release import release_validation as windows

ROOT = Path(__file__).resolve().parents[1]


class QtWheelSbomTests(unittest.TestCase):
    def setUp(self) -> None:
        self.policy = generator.load_policy()
        self.wheels = self.policy[sboms.KEY]["wheels"]
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)

    def stage(self, platform: str, desktop: Path, site: Path | None = None) -> None:
        for wheel in sboms.platform_evidence(self.policy, platform)["wheels"]:
            rows = []
            for member in wheel["files"]:
                source = ROOT / member["path"]
                target = desktop / Path(member["path"]).relative_to("licenses/desktop")
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(source, target)
                if site is not None:
                    installed = site / member["installed_path"]
                    installed.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(source, installed)
                    digest = (
                        base64.urlsafe_b64encode(bytes.fromhex(member["sha256"]))
                        .decode()
                        .rstrip("=")
                    )
                    rows.append(
                        (
                            member["installed_path"],
                            f"sha256={digest}",
                            source.stat().st_size,
                        )
                    )
            if site is not None:
                dist = (site / wheel["files"][0]["installed_path"]).parents[1]
                (dist / "METADATA").write_text(
                    f"Name: {wheel['distribution']}\nVersion: {wheel['version']}\n",
                    encoding="utf-8",
                )
                (dist / "WHEEL").write_text(
                    f"Tag: {sboms.TAGS[platform]}\n", encoding="utf-8"
                )
                with (dist / "RECORD").open(
                    "w", encoding="utf-8", newline=""
                ) as stream:
                    csv.writer(stream).writerows(rows)

    def test_locked_matrix_originals_and_host_install(self) -> None:
        sboms.validate_pins(self.policy, ROOT / "uv.lock")
        sboms.verify_copies(self.policy, ROOT / "licenses/desktop")
        self.assertEqual(len(self.wheels), 4)
        self.assertEqual(sum(len(w["files"]) for w in self.wheels), 18)
        for wheel in self.wheels:
            if wheel["platform"] == generator.host_platform():
                dist = importlib.metadata.distribution(wheel["distribution"])
                sboms.verify_installed(wheel, Path(str(dist.locate_file(""))))

    def test_lock_identity_not_just_a_version_or_hash_in_the_lock(self) -> None:
        linux, windows_wheel = self.wheels[:2]
        for field in ("platform", "filename", "url", "sha256", "size"):
            with self.subTest(field=field):
                rows = [{**linux, field: windows_wheel[field]}, *self.wheels[1:]]
                policy = {
                    **self.policy,
                    sboms.KEY: {**self.policy[sboms.KEY], "wheels": rows},
                }
                with self.assertRaises(sboms.ComplianceError):
                    sboms.validate_pins(policy, ROOT / "uv.lock")
        for rows in (self.wheels[1:], [*self.wheels, linux]):
            policy = {
                **self.policy,
                sboms.KEY: {**self.policy[sboms.KEY], "wheels": rows},
            }
            with self.assertRaises(sboms.ComplianceError):
                sboms.validate_pins(policy, ROOT / "uv.lock")

    def test_member_matrix_rejects_missing_duplicate_and_wrong_paths(self) -> None:
        files = self.wheels[0]["files"]
        for altered in (
            files[:-1],
            [files[1], *files[1:]],
            [{**files[0], "path": self.wheels[1]["files"][0]["path"]}, *files[1:]],
            [{**files[0], "installed_path": "../elsewhere.spdx"}, *files[1:]],
        ):
            self.wheels[0]["files"] = altered
            with self.assertRaises(sboms.ComplianceError):
                sboms.validate_pins(self.policy, ROOT / "uv.lock")

    def test_offline_archive_checks_container_and_members(self) -> None:
        # Use a small ZIP so CI needn't fetch the other OS's binary wheels.
        wheel = self.wheels[-1]
        policy = {sboms.KEY: {"wheels": [wheel]}}
        path = self.root / wheel["filename"]
        with zipfile.ZipFile(path, "w") as archive:
            for member in wheel["files"]:
                archive.write(ROOT / member["path"], member["installed_path"])
        original = path.read_bytes()
        wheel.update(size=len(original), sha256=hashlib.sha256(original).hexdigest())
        sboms.verify_archives(policy, self.root)
        path.write_bytes(original[:-1] + bytes([original[-1] ^ 1]))
        with self.assertRaisesRegex(sboms.ComplianceError, "archive size/hash"):
            sboms.verify_archives(policy, self.root)
        path.write_bytes(original)
        wheel["files"][0]["sha256"] = "0" * 64
        with self.assertRaisesRegex(sboms.ComplianceError, "archive SBOM hash"):
            sboms.verify_archives(policy, self.root)
        wheel["files"].pop()
        with self.assertRaisesRegex(sboms.ComplianceError, "archive SBOM member"):
            sboms.verify_archives(policy, self.root)

    def test_installed_metadata_record_and_unrecorded_file(self) -> None:
        wheel = self.wheels[-1]
        site = self.root / "site-packages"
        self.stage("windows", self.root / "desktop", site)
        sboms.verify_installed(wheel, site)
        document = site / wheel["files"][0]["installed_path"]
        dist = document.parents[1]
        for name, altered, pattern in (
            ("METADATA", "Name: unexpected\nVersion: 0\n", "distribution"),
            ("WHEEL", f"Tag: {sboms.TAGS['linux']}\n", "tag drift"),
            ("RECORD", "", "member drift"),
        ):
            path = dist / name
            original = path.read_bytes()
            path.write_text(altered, encoding="utf-8")
            with (
                self.subTest(name=name),
                self.assertRaisesRegex(sboms.ComplianceError, pattern),
            ):
                sboms.verify_installed(wheel, site)
            path.write_bytes(original)
        record = dist / "RECORD"
        lines = record.read_bytes().splitlines(keepends=True)
        record.write_bytes(b"".join(line.replace(b"/", b"\\") for line in lines))
        sboms.verify_installed(wheel, site)
        # Two spellings of the same installed member still count as a duplicate.
        record.write_bytes(record.read_bytes() + lines[0])
        with self.assertRaisesRegex(sboms.ComplianceError, "RECORD member"):
            sboms.verify_installed(wheel, site)
        record.write_bytes(b"".join([*lines, lines[0]]))
        with self.assertRaisesRegex(sboms.ComplianceError, "RECORD member"):
            sboms.verify_installed(wheel, site)
        record.write_bytes(b"".join(lines).replace(b"sha256=", b"sha1=", 1))
        with self.assertRaisesRegex(sboms.ComplianceError, "RECORD hash/size"):
            sboms.verify_installed(wheel, site)
        record.write_bytes(b"".join(lines))
        (document.parent / "new-unrecorded.spdx").touch()
        with self.assertRaisesRegex(sboms.ComplianceError, "file list"):
            sboms.verify_installed(wheel, site)

    def test_flatpak_checks_inventory_both_copies_and_platform(self) -> None:
        site = self.root / flatpak.SITE_PACKAGES
        desktop = self.root / "share/licenses/mdlogger/desktop"
        self.stage("linux", desktop, site)
        inventory = self.root / flatpak.INVENTORY_DIRECTORY / "desktop-linux.json"
        inventory.parent.mkdir(parents=True)
        inventory.write_text(
            generator.render_inventory("linux", self.policy, {}), encoding="utf-8"
        )
        flatpak.verify_qt_wheel_sboms(self.root, self.policy)
        member = self.wheels[0]["files"][0]
        for path in (
            site / member["installed_path"],
            desktop / Path(member["path"]).relative_to("licenses/desktop"),
        ):
            original = path.read_bytes()
            path.write_bytes(original[1:])
            with (
                self.subTest(path=path),
                self.assertRaisesRegex(sboms.ComplianceError, "file hash"),
            ):
                flatpak.verify_qt_wheel_sboms(self.root, self.policy)
            path.write_bytes(original)
        self.stage("windows", desktop)
        with self.assertRaisesRegex(sboms.ComplianceError, "directories differ"):
            flatpak.verify_qt_wheel_sboms(self.root, self.policy)
        inventory.write_text(
            generator.render_inventory("windows", self.policy, {}), encoding="utf-8"
        )
        with self.assertRaisesRegex(sboms.ComplianceError, "inventory drift"):
            flatpak.verify_qt_wheel_sboms(self.root, self.policy)

    def test_windows_requires_its_copies_but_not_a_whole_installed_wheel(self) -> None:
        self.stage("windows", self.root / "licenses/desktop")
        windows.verify_windows_qt_wheel_sboms(self.root)
        member = self.wheels[1]["files"][0]
        target = self.root / member["path"]
        target.unlink()
        with self.assertRaisesRegex(windows.ReleaseValidationError, "file list"):
            windows.verify_windows_qt_wheel_sboms(self.root)
        shutil.copyfile(ROOT / self.wheels[0]["files"][0]["path"], target)
        with self.assertRaisesRegex(windows.ReleaseValidationError, "file hash"):
            windows.verify_windows_qt_wheel_sboms(self.root)
        shutil.copyfile(ROOT / member["path"], target)
        self.stage("linux", self.root / "licenses/desktop")
        with self.assertRaisesRegex(
            windows.ReleaseValidationError, "directories differ"
        ):
            windows.verify_windows_qt_wheel_sboms(self.root)

    def test_platform_inventories_do_not_claim_a_native_qt_build_sbom(self) -> None:
        for platform in ("linux", "windows"):
            inventory = json.loads(
                generator.render_inventory(platform, self.policy, {})
            )
            rows = inventory[sboms.KEY]["wheels"]
            self.assertEqual({w["platform"] for w in rows}, {platform})
            self.assertEqual(sum(len(w["files"]) for w in rows), 9)
        invalid = copy.deepcopy(self.policy)
        invalid["qt_runtime_attributions"]["exact_build_sbom_available"] = True
        with self.assertRaisesRegex(generator.ComplianceError, "native Qt"):
            generator.validate_qt_runtime_attributions(invalid)
        for render in (
            generator._markdown_desktop_section,
            generator._text_desktop_section,
        ):
            notice = render(self.policy)
            self.assertIn("its platform's nine originals", notice)
            self.assertIn("referenced native Qt module SBOMs are not included", notice)
