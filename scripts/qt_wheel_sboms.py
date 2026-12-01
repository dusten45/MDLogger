"""Verify publisher SBOM originals from the two supported Qt for Python wheels.

These documents describe bindings, tools and their build inputs, not the full
native Qt dependency graph or the contents of a frozen application.
"""

from __future__ import annotations

import base64
import csv
import hashlib
import re
import tomllib
import zipfile
from collections.abc import Mapping
from email.parser import Parser
from pathlib import Path
from typing import Any

KEY = "qt_for_python_wheel_sboms"
PRODUCTS = {
    "PySide6-Essentials": ("pyside6-essentials", "pyside6-tools-essentials"),
    "shiboken6": ("shiboken6",),
}
TAGS = {"linux": "cp310-abi3-manylinux_2_34_x86_64", "windows": "cp310-abi3-win_amd64"}
NATIVE_SBOM_SCOPE = (
    "Complete build dependency coverage of the bundled native Qt libraries."
)


class ComplianceError(RuntimeError):
    """Reviewed policy and distribution evidence diverge."""


def platform_evidence(policy: Mapping[str, Any], platform: str) -> dict[str, Any]:
    evidence = policy[KEY]
    return {
        "scope": evidence["scope"],
        "wheels": [w for w in evidence["wheels"] if w["platform"] == platform],
    }


def validate_pins(policy: Mapping[str, Any], lock_path: Path) -> None:
    """Bind each approved distribution/target to its own uv.lock archive and members."""

    evidence = policy.get(KEY)
    if (
        not isinstance(evidence, dict)
        or not isinstance(evidence.get("scope"), str)
        or not evidence["scope"].strip()
        or not isinstance(evidence.get("wheels"), list)
    ):
        raise ComplianceError("Missing Qt for Python wheel SBOM scope or wheel list")
    try:
        with lock_path.open("rb") as stream:
            locked = tomllib.load(stream)["package"]
    except (OSError, ValueError, KeyError) as error:
        raise ComplianceError(
            f"Cannot read Qt wheel identities from {lock_path}"
        ) from error
    versions = {pkg["name"]: pkg["version"] for pkg in policy["packages"]}
    expected = {(name, platform) for name in PRODUCTS for platform in TAGS}
    seen = set()
    for wheel in evidence["wheels"]:
        if not isinstance(wheel, dict):
            raise ComplianceError("Invalid Qt wheel SBOM record")
        name, platform, version = (
            wheel.get(k) for k in ("distribution", "platform", "version")
        )
        if (
            not isinstance(name, str)
            or not isinstance(platform, str)
            or (name, platform) not in expected
            or (name, platform) in seen
        ):
            raise ComplianceError(
                f"Unexpected or duplicate Qt wheel: {name} / {platform}"
            )
        seen.add((name, platform))
        if version != versions.get(name) or not re.fullmatch(
            r"\d+\.\d+\.\d+", str(version)
        ):
            raise ComplianceError(f"Qt wheel version drift: {name} / {platform}")
        stem = f"{name.lower().replace('-', '_')}-{version}"
        filename = f"{stem}-{TAGS[platform]}.whl"
        archives = [
            archive
            for pkg in locked
            if pkg["name"] == name.lower() and pkg["version"] == version
            for archive in pkg.get("wheels", [])
            if archive["url"].rsplit("/", 1)[-1] == filename
        ]
        if (
            wheel.get("filename") != filename
            or len(archives) != 1
            or wheel.get("url") != archives[0]["url"]
            or type(wheel.get("size")) is not int
            or wheel["size"] <= 0
            or wheel["size"] != archives[0]["size"]
            or not re.fullmatch(r"[0-9a-f]{64}", str(wheel.get("sha256")))
            or f"sha256:{wheel['sha256']}" != archives[0]["hash"]
        ):
            raise ComplianceError(
                f"Qt wheel archive identity differs from uv.lock: {filename}"
            )

        basenames = sorted(
            f"{product}-{version}.{ext}"
            for product in PRODUCTS[name]
            for ext in ("cdx.json", "spdx", "spdx.json")
        )
        files = wheel.get("files")
        if not isinstance(files, list) or len(files) != len(basenames):
            raise ComplianceError(f"Qt wheel SBOM member count drift: {filename}")
        for member, basename in zip(files, basenames, strict=True):
            if (
                not isinstance(member, dict)
                or member.get("installed_path") != f"{stem}.dist-info/sboms/{basename}"
                or member.get("path")
                != f"licenses/desktop/{name.lower()}-{version}/{platform}/sboms/{basename}"
                or not re.fullmatch(r"[0-9a-f]{64}", str(member.get("sha256")))
            ):
                raise ComplianceError(
                    f"Qt wheel SBOM member pin drift: {filename} / {basename}"
                )
    if seen != expected:
        raise ComplianceError(
            f"Missing Qt wheel SBOM records: {sorted(expected - seen)}"
        )


def _sha256(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def _verify_directory(directory: Path, wheel: Mapping[str, Any]) -> None:
    expected = {Path(m["installed_path"]).name: m["sha256"] for m in wheel["files"]}
    actual = {p.name for p in directory.iterdir()} if directory.is_dir() else set()
    if directory.is_symlink() or actual != expected.keys():
        raise ComplianceError(
            f"Qt wheel SBOM file list drift: {directory} ({sorted(actual ^ expected.keys())})"
        )
    for name, digest in expected.items():
        path = directory / name
        if path.is_symlink() or not path.is_file() or _sha256(path) != digest:
            raise ComplianceError(f"Qt wheel SBOM file hash drift: {path}")


def verify_copies(
    policy: Mapping[str, Any], desktop: Path, *, platform: str | None = None
) -> None:
    """Check all repository originals, or only the target's copies in a release."""

    wheels = (
        policy[KEY]["wheels"]
        if platform is None
        else platform_evidence(policy, platform)["wheels"]
    )
    expected = {
        desktop / Path(w["files"][0]["path"]).relative_to("licenses/desktop").parent: w
        for w in wheels
    }
    actual = {
        p for name in PRODUCTS for p in desktop.glob(f"{name.lower()}-*/**/sboms")
    }
    if actual != expected.keys():
        raise ComplianceError(
            f"Qt wheel SBOM directories differ: {sorted(actual ^ expected.keys())}"
        )
    for directory, wheel in expected.items():
        _verify_directory(directory, wheel)


def _is_sbom_member(path: str) -> bool:
    return ".dist-info/sboms/" in path.replace("\\", "/")


def verify_installed(wheel: Mapping[str, Any], site_packages: Path) -> None:
    """Check installed identity, the entire RECORD SBOM list and its actual files."""

    directory = site_packages / Path(wheel["files"][0]["installed_path"]).parent
    dist_info = directory.parent
    expected = {m["installed_path"]: m["sha256"] for m in wheel["files"]}
    try:
        metadata = Parser().parsestr(
            (dist_info / "METADATA").read_text(encoding="utf-8"), headersonly=True
        )
        if (
            re.sub(r"[-_.]+", "-", metadata.get("Name", "")).lower(),
            metadata.get("Version"),
        ) != (wheel["distribution"].lower(), wheel["version"]):
            raise ComplianceError(f"Installed Qt wheel distribution drift: {dist_info}")
        tags = (
            Parser()
            .parsestr((dist_info / "WHEEL").read_text(encoding="utf-8"))
            .get_all("Tag")
        )
        if tags != [TAGS[wheel["platform"]]]:
            raise ComplianceError(f"Installed Qt wheel tag drift: {dist_info}")
        with (dist_info / "RECORD").open(encoding="utf-8", newline="") as stream:
            # The installed RECORD spec permits either separator on Windows;
            # archive members and policy paths always use forward slashes.
            rows = [
                (
                    path.replace("\\", "/") if wheel["platform"] == "windows" else path,
                    digest,
                    size,
                )
                for path, digest, size in csv.reader(stream, strict=True)
                if _is_sbom_member(path)
            ]
        if sorted(path for path, _, _ in rows) != sorted(expected):
            raise ComplianceError(
                f"Installed Qt wheel SBOM RECORD member drift: {dist_info}"
            )
        _verify_directory(directory, wheel)
        for path, digest, size in rows:
            encoded = (
                base64.urlsafe_b64encode(bytes.fromhex(expected[path]))
                .decode("ascii")
                .rstrip("=")
            )
            if digest != f"sha256={encoded}" or size != str(
                (site_packages / path).stat().st_size
            ):
                raise ComplianceError(
                    f"Installed Qt wheel SBOM RECORD hash/size drift: {path}"
                )
    except (OSError, ValueError, csv.Error) as error:
        raise ComplianceError(
            f"Cannot read installed Qt wheel evidence: {dist_info}"
        ) from error


def verify_archives(policy: Mapping[str, Any], wheel_dir: Path) -> None:
    """Recheck original ZIP bytes when all four downloaded wheels are supplied."""

    for wheel in policy[KEY]["wheels"]:
        path = wheel_dir / wheel["filename"]
        if (
            not path.is_file()
            or path.stat().st_size != wheel["size"]
            or _sha256(path) != wheel["sha256"]
        ):
            raise ComplianceError(f"Qt wheel archive size/hash drift: {path}")
        expected = {m["installed_path"]: m["sha256"] for m in wheel["files"]}
        with zipfile.ZipFile(path) as archive:
            members = sorted(
                i.filename
                for i in archive.infolist()
                if not i.is_dir() and _is_sbom_member(i.filename)
            )
            if members != sorted(expected):
                raise ComplianceError(f"Qt wheel archive SBOM member drift: {path}")
            for member in members:
                if hashlib.sha256(archive.read(member)).hexdigest() != expected[member]:
                    raise ComplianceError(
                        f"Qt wheel archive SBOM hash drift: {path.name} / {member}"
                    )
