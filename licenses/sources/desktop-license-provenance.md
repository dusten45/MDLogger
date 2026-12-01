# Desktop legal-file provenance

`licenses/desktop/` contains unmodified upstream legal files and attribution
evidence. Exact paths and SHA256 values are pinned in
`scripts/desktop_license_policy.json`; the generator fails on missing files,
extra/missing wheel legal files, or hash drift.

## Wheel and source evidence

For installed Linux distributions, legal files are collected through
`importlib.metadata.Distribution.files` from the wheels synchronized by the
current `uv.lock`. Flatpak evidence targets Python 3.14, not the default
Python 3.15.2 environment or Windows wheels. The manual policy records the
exact Core Metadata license field or classifier reviewed; the selected license
expression is a separate field, not automatic approval of package metadata.

The following lock-pinned source archives supplied originals that were absent
from, or needed to supplement, the installed wheel evidence:

- openpyxl 3.1.5 sdist:
  <https://files.pythonhosted.org/packages/3d/f9/88d94a75de065ea32619465d2f77b29a0469500e99012523b91cc4141cd1/openpyxl-3.1.5.tar.gz>
  (`sha256:cf0e3cf56142039133628b5acffe8ef0c12bc902d2aadd3e0fe5878dc08d1050`)
- et_xmlfile 2.0.0 sdist:
  <https://files.pythonhosted.org/packages/d3/38/af70d7ab1ae9d4da450eeec1fa3918940a5fafb9055e934af8d6eb0c2313/et_xmlfile-2.0.0.tar.gz>
  (`sha256:dab3f4764309081ce75662649be815c4c9081e88f0837825f90fd28317d4da54`)
- pywin32-ctypes 0.2.3 sdist:
  <https://files.pythonhosted.org/packages/85/9f/01a1a99704853cb63f253eea009390c88e7131c67e66a0a02099a8c917cb/pywin32-ctypes-0.2.3.tar.gz>
  (`sha256:d162dc04946d704503b2edc4d55f3dba5c1d539ead017afa00142c38b9885755`)

Qt/PySide6 6.12.1, cryptography 50.0.2, NumPy 2.5.5 and Windows CPython 3.15.2
source/vendor URLs and verification hashes are recorded in
[desktop-source-offer.md](desktop-source-offer.md).

## Current Qt evidence

Only `PySide6-Essentials 6.12.1` and `shiboken6 6.12.1` are installed. Each
Linux x86_64 and Windows amd64 wheel was checked against PyPI and `uv.lock`;
its members were verified against `RECORD`. All four wheels declare
`License-Expression: LGPL-3.0-only OR GPL-2.0-only OR GPL-3.0-only`. MDLogger
selects `GPL-3.0-only` for the Qt code, not the commercial alternative. Only
the two Windows wheels include `dist-info/licenses/LicenseRef-Qt-Commercial.txt`.
`licenses/desktop/qt-for-python-6.12.1/` retains source license texts, COPYING
files and the two shiboken attributions and notices for code adapted from Python
3.7.0. These notices do not describe the application's installed interpreter.

The two platforms have different publisher build evidence: for each, six
Essentials SBOM files describe the bindings and tools and three describe shiboken.
All 18 SPDX tag/value, SPDX JSON and CycloneDX JSON originals have exact wheel
member names, sizes of the enclosing wheels and SHA256 pins in the policy's
`qt_for_python_wheel_sboms`. The SPDX documents reference separate native Qt
module documents that are not in the wheels. They do not identify every
third-party component in the shipped native Qt libraries or final application.
One module was traced further: the Linux Qt Declarative SDK's SPDX matches
the wheel's external checksum, and its library and paired module sources were
compared against the wheel and source offer. See the [Qt Declarative comparison](desktop-source-offer.md#qt-declarative-on-linux).

The verified `qt-everywhere-src-6.12.1.tar.xz` supplied 373 `LICENSES/*.txt`
members. Grouping by upstream filename and byte hash retains 69 files (68
different byte sequences); the `GPL-2.0-only` and `GPL-2.0-or-later` names are
preserved even though those texts are identical. Every member and digest is in
`licenses/desktop/qt-6.12.1/LICENSES-MANIFEST.json`.

`QT-THIRD-PARTY-ATTRIBUTIONS.json` in that directory was rebuilt from the
verified archive's `qt_attribution.json` records, excluding tests and examples
directories. Its 100 records reference 74 unmodified files. These include
both libjpeg `LicenseFiles`, TIFF/WebP notices for the image-format plugins,
WebP's authors and additional patent grant, and seven original attribution
inputs with literal newlines or duplicate keys that a JSON rendering cannot
reproduce byte-for-byte. Relative legal-file paths are resolved at the source
record, including references shared by several records. This is a conservative
cross-platform source superset, not a declaration that every item is linked.

`licenses/inventory/qt-third-party-runtime-linux-flatpak.json` records the
remaining Essentials ELF bindings, libraries, plugins and tools with exact
wheel paths, sizes and hashes. ICU 73.2 is verified through `u_getVersion_73`;
its full release license is retained under `licenses/desktop/icu-73.2/`.
The umbrella PySide6 package, Addons and the WebEngine, Pdf, Multimedia,
Chromium and FFmpeg runtimes are excluded. Windows requires separate
inspection of the final PyInstaller payload; neither the wheel SBOMs nor the
source-derived index is that inventory.

## Windows runtime and build components

For standard Windows x86_64, uv 0.13.10 selects python-build-standalone
20261124 CPython 3.15.2, not the python.org installer. The stripped archive
supplied `python/LICENSE.txt`, including the Microsoft Distributable Code terms.
The matching full archive supplied its native notices and `python/PYTHON.json`,
which reports `x86_64-pc-windows-msvc`, `pgo` and `Py_GIL_DISABLED=0`.
`licenses/desktop/cpython-3.15.2/VENDOR-MANIFEST.json` records the source
archive, member and SHA256 for each retained original.

CPython's `Doc/license.rst` is retained beside the `Modules/expat/COPYING` it
includes: the CPython copy credits the Expat maintainers through 2025, the
vendor's separate notice through 2022. The documentation also preserves the
Unicode License v3 for the Unicode data and the ISC notice for the profiling
library's d3.js. The HACL* generated-code MIT notice comes from the exact
revision in CPython's `Misc/sbom.spdx.json` and matches its vendored C header
comment. The vendor's `_uuid` notice is retained because `PYTHON.json` names it;
the Windows extension links the system RPC library, not a bundled libuuid DLL.
These records describe inputs to the interpreter; the Windows PyInstaller TOC
determines the application's payload.

The policy also inventories distributed build components even though their
packages are development dependencies:

- PyInstaller 6.22.3 bootloader/loader code: `GPL-2.0-or-later WITH
  Bootloader-exception`; embedded runtime hooks: `Apache-2.0`.
- pyinstaller-hooks-contrib 2026.9 runtime hooks: `Apache-2.0`, including
  `pyi_rth_pyqtgraph_multiprocess.py`.
- Inno Setup 6 loader/uninstaller: `LicenseRef-Inno-Setup`.
- Qt 6.12.1 Windows D3D12MemoryAllocator: `MIT`; Wintab:
  `LicenseRef-Lcs-Telegraphics`.
- The two Windows Qt for Python wheels each carry six Microsoft Visual C++
  runtime DLLs, all with PE file version `14.44.35211.0`. The filenames and
  versions coincide, but each wheel has distinct bytes. See
  `licenses/desktop/qt-for-python-6.12.1/WINDOWS-VC-RUNTIME-MANIFEST.json`
  for the exact member paths, sizes and hashes. The policy also references the
  Visual Studio 2022 REDIST list and the runtime EULA; neither proves that a
  given wheel copy is an unmodified redistributable or that its distributor
  meets the applicable license conditions.

Their original texts remain in the corresponding versioned directories;
the policy records every path and hash.

## Composite package review

- `cryptography 50.0.2`: upstream metadata is `Apache-2.0 OR BSD-3-Clause`;
  MDLogger explicitly selects `BSD-3-Clause` for the Python package and retains
  the umbrella file plus both upstream alternative texts. The Python 3.14 Linux
  wheel also carries exact wheel SBOM evidence under
  `licenses/desktop/cryptography-50.0.2/sboms/`: `sbom.json` identifies a
  statically built OpenSSL 4.0.3 (`no-shared`), while
  `cryptography-rust.cyclonedx.json` records 39 Rust build components. The Rust
  SBOM is retained as wheel build provenance, not as an object-level linker map.
- `et_xmlfile 2.0.0`: the metadata says MIT, but `LICENCE.python` discloses
  Python standard-library-derived code. MIT and the Python Software Foundation
  license are both retained.
- `NumPy 2.5.5`: the Linux CPython 3.14 x86_64 wheel (SHA256
  `c48960d420e90cf305cb1fde0d4e6082cc90512cda87a9acf0b6e04e91cf4abe`)
  and Windows CPython 3.15 win_amd64 wheel (SHA256
  `ae9cfe4e985139c5f2db69d4310de7348bd0abc02cfdc06991c4419065f6fdca`)
  were downloaded and checked against PyPI and `uv.lock`. Each wheel declares
  17 files in `METADATA` and includes three further legal files in the package
  tree. All 20 per platform match their wheel `RECORD` digests. Under
  `licenses/desktop/numpy-2.5.5/`, Linux originals follow the wheel paths with
  the `.dist-info/` prefix removed; the Windows main notice is
  `licenses/LICENSE-windows.txt`, and its other originals are under `windows/`.
  The original line endings were preserved. Both main notices identify
  OpenBLAS, LAPACK and **statically linked** `libgfortran`; the Linux wheel
  no longer carries standalone `libgfortran` or `libquadmath` files. The
  Windows wheel also carries a Microsoft C++ runtime DLL not described in the
  wheel's NumPy license text. See the [source directions](desktop-source-offer.md#numpy-native-runtime-source)
  for native build evidence and redistribution limitations.
- `pyqtgraph 0.14.0`: the package MIT license, CC-BY-4.0 CET license,
  ColorCET/Peter Kovesi attribution, CC0 legal code, turbo Apache-2.0 marker and
  full Apache text are retained.

## Packaging exclusions

Both PyInstaller's pyqtgraph hook and the Flatpak's full wheel would normally
include all of `pyqtgraph/colors/maps`. The files `PAL-relaxed.hex` and
`PAL-relaxed_bright.hex` contain no copyright, attribution, or SPDX identifier,
and the upstream tag does not provide enough evidence to determine their
license. MDLogger does not use either palette, so the developer decided to
exclude them from both supported desktop distributions.

`MDLogger.spec` filters both palette files from PyInstaller's collected data;
Flatpak removes and checks them after wheel installation. Windows also excludes
unused `opengl32sw.dll`, PDF bindings/plugin/runtime, the orphan WebEngine
Designer plugin and Chromium `icudtl.dat`. Flatpak removes orphan WebEngine/Pdf
plugins and QtQuick/Pdf QML. These exclusions are enforced by packaging tests
and payload verification; no packaging change is implied by this document.

## Historical acquisition evidence

The earlier Qt 6.11.1/Addons, CPython 3.13 and PyInstaller 6.21.0 review is
preserved with its original paths, hashes and source directions in
[commit a0d62bf3511a7be3a3313d2db7b1a4948b5209c9](https://github.com/dusten45/MDLogger/tree/a0d62bf3511a7be3a3313d2db7b1a4948b5209c9/licenses).
It is historical evidence, not a description of the current payload.

That Qt source review recorded 402 `LICENSES` members, 83 distinct texts,
123 attributions and 88 referenced legal files. The old Addons wheel reported
QtWebEngine 6.11.1, Chromium 140.0.7339.225 and FFmpeg 7.1.3 (LGPL 2.1 or later);
its Qt source recorded Chromium base 140.0.7339.264 with security patches through
148.0.7778.96. Chromium's official license tool generated the 262-component
Linux source-credit superset twice with SHA256
`dcff1f0db5c1c9a52d633a50504d68483bb916a9e6356ef7e8641f579aa96816`.
Those source supersets were not exact-build SBOMs either.
