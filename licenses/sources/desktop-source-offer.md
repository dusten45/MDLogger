# Desktop corresponding-source information

MDLogger selects the **GPL-3.0-only** alternative for PySide6-Essentials,
shiboken6 and their bundled Qt 6.12.1 libraries. The project does not patch their sources.
Python defaults to 3.15.2; the Linux Flatpak uses the Python 3.14 interpreter
provided by the Freedesktop 26.08 runtime. The platform inventories distinguish
these targets and must not be treated as interchangeable binary evidence.

## Verified Qt and PySide source archives

Both archives were downloaded and hashed on 2026-12-01. The Qt archive's size
and SHA256 match the official Metalink. The PySide Metalink published the size
but no SHA256 at review time: its measured digest matched the bytes from
[Qt's master server](https://master.qt.io/official_releases/QtForPython/pyside6/PySide6-6.12.1-src/pyside-setup-everywhere-src-6.12.1.tar.xz)
and two independently listed mirrors (FAU and Constant). All 4,741 exported
file paths and contents were checked against the [upstream v6.12.1 commit](https://code.qt.io/cgit/pyside/pyside-setup.git/commit/?id=64a6b68ee0c82fe10e73235113f6362593c33a9a);
the release tarball contains the targets of three Git symlinks as ordinary
files. This is not detached-signature verification.

| Archive | Size (bytes) | SHA256 |
| --- | ---: | --- |
| `qt-everywhere-src-6.12.1.tar.xz` | 444372928 | `cedb7a6dd4aec5d1c9d03df46028a523c9a274869528a6f3041667f47d14966f` |
| `pyside-setup-everywhere-src-6.12.1.tar.xz` | 18260624 | `0aa1cc6fccad1a3d326c01a793597d2c7cc9c81a9da2c2dd37e5d0bab04f2300` |

- Qt source: <https://download.qt.io/official_releases/qt/6.12/6.12.1/single/qt-everywhere-src-6.12.1.tar.xz>
- Qt metadata: <https://download.qt.io/official_releases/qt/6.12/6.12.1/single/qt-everywhere-src-6.12.1.tar.xz.meta4>
- PySide source: <https://download.qt.io/official_releases/QtForPython/pyside6/PySide6-6.12.1-src/pyside-setup-everywhere-src-6.12.1.tar.xz>
- PySide metadata: <https://download.qt.io/official_releases/QtForPython/pyside6/PySide6-6.12.1-src/pyside-setup-everywhere-src-6.12.1.tar.xz.meta4>

The matching PySide source originals are retained under
`licenses/desktop/qt-for-python-6.12.1/`, including the original Python 3.7.0
attributions and notices for shiboken's buffer interface and signature support.
The commercial license files in the Windows wheels are metadata evidence, not
the project's selected license. The release source's GPL text, alternative
license texts, exceptions and COPYING files are retained separately.

The verified Qt archive contains 373 `LICENSES` members, represented by 69
filename/content combinations. Their byte hashes and source paths are recorded
in `licenses/desktop/qt-6.12.1/LICENSES-MANIFEST.json`. The attribution document
in that directory contains 100 records and 74 legal originals. Its scope is
qtbase, qtdeclarative, qtimageformats, qtlanguageserver, qtlottie, qtquicktimeline,
qtshadertools, qtsvg, qttools, qttranslations and qtwayland. This cross-platform
source superset excludes tests/examples directories and unused Addons, WebEngine,
Pdf and Multimedia modules. It is not an exact third-party inventory of the
compiled native Qt libraries.

## Essentials-only distribution

The umbrella `PySide6` dependency is not installed. Only
`PySide6-Essentials==6.12.1` and `shiboken6==6.12.1` are installed. These provide
QtCore, QtGui, QtWidgets and QtSvg used by the app, QtTest used by tests, and the
Qt modules loaded by pyqtgraph without requiring Addons.

QtWebEngine/Chromium, Qt Multimedia/FFmpeg and Qt Pdf runtimes are not shipped.
The Essentials wheel nevertheless contains orphan Designer/Pdf plugins that
depend on the absent optional runtimes. Flatpak explicitly removes
`PySide6/Qt/plugins/designer/libqwebengineview.so`,
`PySide6/Qt/plugins/imageformats/libqpdf.so` and
`PySide6/Qt/qml/QtQuick/Pdf/`. The final-image verifier rejects their presence.
Windows excludes the PDF bindings/plugin, orphan WebEngine Designer plugin,
Chromium `icudtl.dat` resource and unused software OpenGL renderer in
`MDLogger.spec`.

Every remaining Essentials ELF binding, Qt library, plugin and tool is recorded
in `licenses/inventory/qt-third-party-runtime-linux-flatpak.json`. The module
inventory records the larger Essentials payload, not merely the four direct
application imports. Windows must instead inspect its actual PyInstaller TOC.
Separately, the locked wheels include platform-specific publisher SBOMs for
the PySide bindings, tools and shiboken. All 18 originals and their exact wheel
records are pinned in `scripts/desktop_license_policy.json`. The bindings' SPDX
specifies external native Qt module documents that the wheels do not include;
neither those references nor the source index is a complete native Qt SBOM.

### Qt Declarative on Linux

The x86_64 wheel's external SPDX checksum matches
`sbom/qtdeclarative-6.12.1.spdx` in Qt's [matching SDK package](https://download.qt.io/online/qtsdkrepository/linux_x64/desktop/qt6_6121/qt6_6121/qt.qt6.6121.linux_gcc_64/6.12.1-0-202611180427qtdeclarative-Linux-RHEL_9_6-GCC-Linux-RHEL_9_6-X86_64.7z)
(archive SHA256 `f1099a9debf5c610ea4d59504dda85b62536febc62e68f47e47cb65c870f08d5`).
The SDK and wheel copies of `libQt6Qml.so.6` have the same SHA256:
`3b449c1eefd3a82e745c5c122b847f86182ef2d2e4202ee37227f6b43fda646f`.
The SDK SPDX identifies build revision `c0200bd58c47fbd757481c35349302f49a8a09fc`.
Every one of the 56,412 regular files in the [paired SDK source archive](https://download.qt.io/online/qtsdkrepository/all_os/qt/qt6_6121_unix_line_endings_src/qt.qt6.6121.src/6.12.1-0-202611180426qtdeclarative-everywhere-src-6.12.1.tar.xz)
(SHA256 `ab5ba4e72463af4ee2fdd5974f363c23011589c44481f2328bc44d2105d0aba6`)
is byte-identical to its counterpart in the aggregate archive offered above.
Of 24,011 file checksums in the SDK's accompanying source SPDX, 23,997 match
the export. The only exceptions are the generated `.tag` and 13 Git control
files (`.gitignore` and `.gitattributes`) omitted from the source exports.
This comparison covers this Linux module, not the entire wheel or Windows.

The Linux Essentials wheel also bundles **ICU 73.2**, verified directly using
`u_getVersion_73`, rather than a version inferred from Qt's source configuration.
Its exact release license, including dictionary and time-zone notices, is
retained at `licenses/desktop/icu-73.2/LICENSE` (SHA256
`f3005e195ff74d8812cc1f182a1c446fab678d70a10e3dada497585befee5416`).
Source: <https://github.com/unicode-org/icu/tree/release-73-2>.
The latest Qt wheel determines this native ABI dependency; it is not replaced
independently with an incompatible ICU release. Its three shared libraries have
separate wheel and final-image hashes, measured from the actual SDK build.

## Linux cryptography and OpenSSL source

The Python 3.14 Linux `cryptography==50.0.2` wheel ships exact OpenSSL and Rust
build-provenance SBOM files, retained under
`licenses/desktop/cryptography-50.0.2/sboms/`. They identify OpenSSL 4.0.3 built
with `no-shared` and 39 Rust build components. The Rust document is not an
object-level linker map. Python 3.15 uses a different wheel, so its installed
binary bytes must not be passed off as Flatpak evidence.

- cryptography source: <https://files.pythonhosted.org/packages/9d/af/182eb91b0df3fe75c4d9f26fe70684569566745f6ba7e5c9c73a862c5252/cryptography-50.0.2.tar.gz>
- cryptography SHA256: `7b46165bb56eb4704e2eaaf86f3c940d19154535d9b0ca7d6d590b04060e00d5`
- OpenSSL source: <https://github.com/openssl/openssl/releases/download/openssl-4.0.3/openssl-4.0.3.tar.gz>
- OpenSSL SHA256 from the wheel SBOM: `325b5c806167c13b40b1ffeadfe0248197c00eccc4cf123ec1e28d2d2fd216d9`

## NumPy native runtime source

Both NumPy 2.5.5 release wheels used here identify OpenBLAS/LAPACK and
statically linked GCC `libgfortran` in their platform-specific `LICENSE.txt`.
The Linux wheel no longer ships a separate `libgfortran` or `libquadmath`.
All wheel legal originals remain under `licenses/desktop/numpy-2.5.5/`;
the [wheel provenance](desktop-license-provenance.md#composite-package-review)
identifies the two wheel hashes and where the Windows originals are retained.

The following archives were downloaded and hashed on 2026-12-01. The NumPy sdist digest
and size match both PyPI and `uv.lock`. GitHub's build-recipe archive omits
the OpenBLAS submodule contents, so **both** native source archives are listed.

| Archive | Bytes | SHA256 |
| --- | ---: | --- |
| [NumPy 2.5.5 sdist](https://files.pythonhosted.org/packages/4e/3a/8770c288c47f0b5c2a786d3c20e79f66fd245f2d42cd232d7cd5e00e83e5/numpy-2.5.5.tar.gz) | 20873892 | `5cddc243c75114ba845f01b1f87aca1572dbf7b6c2d88636ed3e1d2bccd7f1bf` |
| [OpenBLAS/LAPACK source](https://github.com/OpenMathLib/OpenBLAS/archive/1ad90fb122f1e5d06646c40d807c7d48f38f7d9b.tar.gz) | 25578277 | `416fb9c60c551ae2dc36124e092948274931acf6af49e9d64e9fdf558d51be93` |
| [scipy-openblas64 build recipe and patches](https://github.com/MacPython/openblas-libs/archive/596ed7c42625e6a85b03cd1112b019d2e4c4b350.tar.gz) | 406948 | `2b5c5ce203fa20a6f70931a87c112e721b8563f960847362cbe066cb4dcee94f` |

Both wheels' `numpy/__config__.py` identifies `scipy-openblas` version
`0.3.34.237.2`. The Windows OpenBLAS DLL is byte-identical to its counterpart
in the [matching PyPI build](https://pypi.org/project/scipy-openblas64/0.3.34.237.2/#files).
The repaired Linux `.so` is **not** byte-identical: its `.text`, `.rodata`,
`.data`, and GNU build ID match the manylinux x86_64 vendor library, whose
SHA256 starts with `4b78795a`, also present in the repaired filename. The PyPI
provenance for both vendor wheels identifies the same successful
[publishing workflow](https://github.com/MacPython/openblas-libs/actions/runs/39048610721).
Its recipe pins the OpenBLAS submodule to `1ad90fb122f1e5d06646c40d807c7d48f38f7d9b`.
The vendor wheels' own license texts are retained as build evidence. Neither
the notices nor this comparison establish the exact GCC revision for the static
[libgfortran](https://gcc.gnu.org/git/?p=gcc.git;a=tree;f=libgfortran) code;
that link is not a verified matching GCC source snapshot.

The Windows wheel also includes Microsoft `msvcp140.dll` version `14.40.33810.0`
under a hash-suffixed filename. Its 575056 bytes (SHA256
`a4c2229bdc2a2a630acdc095b4d86008e5c3e3bc7773174354f3da4f5beb9cde`) match
`msvcp140.dll_amd64` in the minimum x64 cabinet of Microsoft's [version-matched
redistributable](https://download.visualstudio.microsoft.com/download/pr/1754ea58-11a6-44ab-a262-696e194ce543/3642E3F95D50CC193E4B5A0B0FFBF7FE2C08801517758B4C8AEB7105A091208A/VC_redist.x64.exe)
(installer SHA256 `3642e3f95d50cc193e4b5a0b0ffbf7fe2c08801517758b4c8aeb7105a091208a`).
It is not covered by NumPy's BSD license. The
[Microsoft runtime terms](https://visualstudio.microsoft.com/license-terms/vs2022-cruntime/)
grant installation and use; they do **not** by themselves grant redistribution.
The [Visual Studio 2022 REDIST list](https://learn.microsoft.com/en-us/visualstudio/releases/2022/redistribution#visual-c-runtime-files)
requires a licensed Visual Studio user, unmodified covered files, and compliance
with the applicable Visual Studio edition's terms. Originals from Microsoft are
retained separately under `windows/microsoft/` in the NumPy evidence directory;
they were not in the NumPy wheel. The Windows release owner must check the
actual packaged DLL and the distributor's rights before shipping it.

## Windows runtime and build components

The Windows runtime is **CPython 3.15.2, python-build-standalone 20261124**.
uv 0.13.10 lists `cpython-3.15.2-windows-x86_64-none` as the default variant,
not a free-threaded or debug build. Its [download catalogue](https://raw.githubusercontent.com/astral-sh/uv/e3e7c1eacb980339352a5ad69affcd3b6c206c92/crates/uv-python-managed/download-metadata.json)
pins the stripped runtime. Both downloaded binaries matched the publisher's
[SHA256SUMS](https://github.com/astral-sh/python-build-standalone/releases/download/20261124/SHA256SUMS)
and GitHub release asset digests. They are not corresponding-source archives.

| Verified artifact | Size (bytes) | SHA256 |
| --- | ---: | --- |
| [Windows runtime selected by uv](https://releases.astral.sh/github/python-build-standalone/releases/download/20261124/cpython-3.15.2%2B20261124-x86_64-pc-windows-msvc-install_only_stripped.tar.gz) | 24832982 | `547cdbb844edc425b235513fdf0267f64e8e59c8f484527bb7ef92d3aad91dd9` |
| [Matching PGO full build](https://github.com/astral-sh/python-build-standalone/releases/download/20261124/cpython-3.15.2%2B20261124-x86_64-pc-windows-msvc-pgo-full.tar.zst) | 53338101 | `853c4d96e7af51762b7f060d3fc5431faef56597bc9c462123ce5c236b811ced` |
| [CPython upstream source](https://www.python.org/ftp/python/3.15.2/Python-3.15.2.tar.xz) | 27960396 | `8b5536d280142ecf6cdfe15d12a21ba1c65e300bbf7b28a8d0cdb849575797de` |
| [Vendor build scripts and Windows patches](https://github.com/astral-sh/python-build-standalone/archive/48d61fcd7d85d7013b95576f62f779008c316a63.tar.gz) | 418075 | `ca344c08ea7717d1b81fc915f4545098e0c60483137dbc47ce3c3588389e53dc` |
| [HACL* source used by CPython](https://github.com/hacl-star/hacl-star/archive/8ba599b2f6c9701b3dc961db895b0856a2210f76.zip) | 13091579 | `61e48893f37cb2280d106cefacf6fb5afe84edf625fec39572d0ee94e1018f26` |

The vendor source snapshot is pinned to the release tag's commit; its hash was
measured on download. Its `pythonbuild/downloads.json` identifies the exact
CPython tarball and dependency inputs. The CPython hash also matches the
[python.org release record](https://www.python.org/downloads/release/python-3152/);
CPython's source SBOM pins the HACL* archive. No signature check is claimed.

`licenses/desktop/cpython-3.15.2/VENDOR-MANIFEST.json` maps each retained
original to its archive member. The installed composite LICENSE includes the
Microsoft Distributable Code terms. The full archive's native notices and
`PYTHON.json` describe the interpreter build, not the final PyInstaller payload
or the python.org Windows installer. tkinter and pip are not inventoried as
application runtime components.

PyInstaller 6.22.3 bootloader/loader code is distributed under
`GPL-2.0-or-later WITH Bootloader-exception`; its runtime hooks and
pyinstaller-hooks-contrib 2026.9 runtime hooks use `Apache-2.0`. Their originals
are retained in the corresponding versioned directories. Windows Qt includes
D3D12MemoryAllocator and Wintab; their exact Qt 6.12.1 source texts are retained.
Both Windows Qt for Python wheels also carry Microsoft Visual C++ 14.44 runtime
DLLs; the per-wheel hashes are in the Qt for Python Windows VC runtime manifest.
Before redistribution, check the actual final DLLs and applicable permission
under the [VS 2022 REDIST terms](https://learn.microsoft.com/en-us/visualstudio/releases/2022/redistribution).
Neither wheel inclusion nor the runtime EULA alone establishes that permission.
Inno Setup 6 loader/uninstaller notices remain under `licenses/desktop/innosetup-6/`.

## Verification and release delivery

Recheck the official URLs, archive sizes and hashes for every release. For
example, `sha256sum qt-everywhere-src-6.12.1.tar.xz` must match the digest above.
Generate/check Linux native evidence using a Python 3.14 environment matching
Flatpak, not the default Python 3.15 environment. Run
`scripts/generate_desktop_licenses.py --check`, then verify both the wheel phase
and the stripped final Flatpak image using
`scripts/verify_flatpak_license_payload.py`. A final-image hash must come from
the actual SDK build; it must never be copied from an older release or assumed
equal to the raw wheel hash. Windows release hosts separately inspect their
PyInstaller and installed Inno Setup payloads.

MDLogger source and packaging files are available from the release's immutable
tag or commit in <https://github.com/dusten45/MDLogger>; GitHub Releases provide
the tag's `Source code (zip)` and `Source code (tar.gz)` downloads. The combined
desktop workflow retains its additional `MDLogger-<version>-source.tar.gz` and
release manifest as internal Actions artifacts, not as public release assets.
Internal artifacts are verification evidence, not a substitute for public
source access.

For unmodified third-party libraries, the current policy is to provide the
upstream URLs and recorded hashes above, not attach source archives to each
release. `scripts/release/third_party_source_delivery.json` records
`upstream_urls_documented_in_source_offer` and
`workflow_downloads_or_attaches_archives: false`. Its reference to
**GPL-3.0 Section 6(d)** describes the intended delivery approach, not a finding
that every source-delivery obligation has been met.

The canonical public source-information page is
<https://github.com/dusten45/MDLogger/blob/main/licenses/sources/desktop-source-offer.md>.
Distributed notices link there because Windows deliberately omits
`licenses/sources/`. This is a moving branch page; for an older binary, consult
this file at its actual release tag or commit rather than assume the current
versions match. Release directions should identify that revision and keep the
source-information link accessible alongside the object-code download.

The release reviewer must check equivalent, free source access and continued
availability for the applicable period. If a required upstream source becomes
unavailable, the distributor must address that gap; the current workflows do
not provide an automatic mirror. URLs and hashes alone do not establish legal
compliance or resolve the NumPy libgfortran revision and native Qt SBOM coverage limitations
above. This document is source-location and provenance guidance, not a legal
compliance guarantee or a separate written source offer.
