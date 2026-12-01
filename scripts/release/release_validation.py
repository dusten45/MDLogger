#!/usr/bin/env python3
"""Shared, platform-independent checks for desktop release artifacts."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from scripts import qt_wheel_sboms

PROJECT_ROOT = Path(__file__).resolve().parents[2]

WINDOWS_REQUIRED_FILES = (
    "MDLogger.exe",
    "LICENSE",
    "THIRD_PARTY_NOTICES.txt",
    "licenses/desktop/qt-6.12.1/LICENSES/GPL-3.0-only.txt",
    "licenses/desktop/cryptography-50.0.2/licenses/LICENSE",
    "licenses/desktop/cryptography-50.0.2/licenses/LICENSE.APACHE",
    "licenses/desktop/cryptography-50.0.2/licenses/LICENSE.BSD",
    "licenses/desktop/cffi-2.1.1/licenses/LICENSE",
    "licenses/desktop/pycparser-3.12/licenses/LICENSE",
)
WINDOWS_FORBIDDEN_FILES = (
    "PAL-relaxed.hex",
    "PAL-relaxed_bright.hex",
    "opengl32sw.dll",
    "qpdf.dll",
    "Qt6Pdf.dll",
    "qwebengineview.dll",
    "icudtl.dat",
    "_tkinter.pyd",
    "tcl86t.dll",
    "tk86t.dll",
    "tcl90.dll",
    "tcl9tk90.dll",
)
WINDOWS_FORBIDDEN_PATHS = (
    "licenses/inventory",
    "licenses/sources",
    "licenses/desktop/cryptography-50.0.2/sboms",
    "licenses/desktop/icu-73.2",
    "licenses/desktop/jeepney-0.9.0",
    "licenses/desktop/secretstorage-3.5.0",
    "licenses/desktop/qt-6.12.1/qtwebengine",
    "licenses/desktop/qt-6.12.1/qtmultimedia",
)


class ReleaseValidationError(RuntimeError):
    """Raised when a release artifact violates a required invariant."""


def sha256_file(path: Path) -> str:
    """Return the SHA-256 digest of one regular file."""

    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def verify_checksum_file(path: Path, checksum_path: Path) -> None:
    """Require a standard single-file checksum sidecar to match ``path``."""

    if not path.is_file():
        raise ReleaseValidationError(f"Artifact is missing: {path}")
    if not checksum_path.is_file():
        raise ReleaseValidationError(f"Checksum sidecar is missing: {checksum_path}")

    expected_line = f"{sha256_file(path)}  {path.name}\n"
    actual_line = checksum_path.read_text(encoding="ascii")
    if actual_line != expected_line:
        raise ReleaseValidationError(
            f"Checksum sidecar does not match artifact: {checksum_path}"
        )


def verify_windows_payload(root: Path) -> None:
    """Validate the legal-file and exclusion contract of an installed Windows payload."""

    if not root.is_dir():
        raise ReleaseValidationError(f"Windows payload directory is missing: {root}")

    missing = [
        str(root / relative)
        for relative in WINDOWS_REQUIRED_FILES
        if not (root / relative).is_file()
    ]
    if missing:
        raise ReleaseValidationError(
            "Windows payload is missing required files: " + ", ".join(missing)
        )

    unexpected = [
        str(root / relative)
        for relative in WINDOWS_FORBIDDEN_PATHS
        if (root / relative).exists()
    ]
    if unexpected:
        raise ReleaseValidationError(
            "Windows payload contains Linux-only license evidence: "
            + ", ".join(unexpected)
        )

    forbidden_lower = {name.lower() for name in WINDOWS_FORBIDDEN_FILES}
    palettes = sorted(
        str(path)
        for path in root.rglob("*")
        if path.is_file() and path.name.lower() in forbidden_lower
    )
    if palettes:
        raise ReleaseValidationError(
            "Windows payload contains excluded pyqtgraph palettes or forbidden binaries: "
            + ", ".join(palettes)
        )

    verify_windows_cpython_runtime(root)
    verify_windows_qt_wheel_sboms(root)


def verify_windows_cpython_runtime(root: Path) -> None:
    """Check the actual payload against the policy-pinned manifest in the checkout."""

    try:
        version = (PROJECT_ROOT / ".python-version").read_text(encoding="ascii").strip()
        match = re.fullmatch(r"3\.([0-9]+)\.[0-9]+", version)
        if not match:
            raise ReleaseValidationError(f"Expected an exact CPython 3 pin: {version}")
        dll = f"python3{match[1]}.dll"
        dll_path = Path("_internal", dll)
        manifest_path = Path(f"licenses/desktop/cpython-{version}/VENDOR-MANIFEST.json")
        canonical = (PROJECT_ROOT / manifest_path).read_bytes()
        manifest_hash = hashlib.sha256(canonical).hexdigest()
        policy = json.loads(
            (PROJECT_ROOT / "scripts/desktop_license_policy.json").read_bytes()
        )
        pins = [
            entry["sha256"]
            for component in policy["components"]
            if component["name"] == "CPython runtime and standard library"
            for entry in component["license_files"]
            if entry["path"] == manifest_path.as_posix()
        ]
        if pins != [manifest_hash]:
            raise ReleaseValidationError(
                f"Unpinned CPython vendor manifest: {manifest_path}"
            )

        manifest = json.loads(canonical)
        binary = manifest["runtime_binary"]
        if (
            manifest["version"] != version
            or not isinstance(binary, dict)
            or binary.get("archive") != "install_only_stripped"
            or binary.get("member") != f"python/{dll}"
            or binary.get("path") != dll_path.as_posix()
            or type(binary.get("size")) is not int
            or binary["size"] <= 0
            or not re.fullmatch(r"[a-f0-9]{64}", str(binary.get("sha256")))
        ):
            raise ReleaseValidationError(
                f"Invalid CPython runtime pin in {manifest_path}"
            )

        # Never read a digest or choose a DLL path from the payload's own manifest.
        for relative, size, digest in (
            (manifest_path, len(canonical), manifest_hash),
            (dll_path, binary["size"], binary["sha256"]),
        ):
            path = root / relative
            if (
                path.is_symlink()
                or not path.is_file()
                or not path.resolve().is_relative_to(root.resolve())
            ):
                raise ReleaseValidationError(
                    f"Windows CPython file missing from payload: {path}"
                )
            if path.stat().st_size != size or sha256_file(path) != digest:
                raise ReleaseValidationError(
                    f"Windows CPython file differs from reviewed bytes: {path}"
                )
    except (KeyError, OSError, TypeError, ValueError) as error:
        raise ReleaseValidationError(
            f"Cannot verify Windows CPython runtime: {error}"
        ) from error


def verify_windows_qt_wheel_sboms(root: Path) -> None:
    # A frozen subset is not a wheel installation. Check the originals delivered
    # to the user; the generator separately checks the build venv's dist-info.
    try:
        policy = json.loads(
            (PROJECT_ROOT / "scripts/desktop_license_policy.json").read_bytes()
        )
        qt_wheel_sboms.validate_pins(policy, PROJECT_ROOT / "uv.lock")
        qt_wheel_sboms.verify_copies(
            policy, root / "licenses/desktop", platform="windows"
        )
    except (OSError, ValueError, qt_wheel_sboms.ComplianceError) as error:
        raise ReleaseValidationError(
            f"Windows Qt wheel SBOM validation failed: {error}"
        ) from error


def parse_args(arguments: list[str] | None = None) -> argparse.Namespace:
    """Parse command-line arguments."""

    parser = argparse.ArgumentParser(description="Validate desktop release artifacts")
    commands = parser.add_subparsers(dest="command", required=True)

    windows = commands.add_parser("windows-payload")
    windows.add_argument("--root", type=Path, required=True)

    checksum = commands.add_parser("checksum")
    checksum.add_argument("--artifact", type=Path, required=True)
    checksum.add_argument("--sidecar", type=Path, required=True)

    return parser.parse_args(arguments)


def main(arguments: list[str] | None = None) -> int:
    """Run one shared release validation command."""

    args = parse_args(arguments)
    try:
        if args.command == "windows-payload":
            verify_windows_payload(args.root)
        else:
            verify_checksum_file(args.artifact, args.sidecar)
    except ReleaseValidationError as error:
        print(f"ERROR: {error}")
        return 1
    print("OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
