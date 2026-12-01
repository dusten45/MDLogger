# MDLogger

An unofficial match logging and analytics tool for Yu-Gi-Oh! MASTER DUEL, with Korean, English, and Japanese interfaces.

- Record ranked, rating, and event matches; view personal results and statistics.
- Windows and Linux desktop apps keep records in local, separate guest/account databases. Registered accounts support cross-device synchronization and conflict resolution.
- The web/PWA requires an account and a network connection for match operations. Installing the PWA does not enable offline match storage.
- The display language is stored on each device or browser, not in the account. The desktop app applies language changes on restart; the web app applies them immediately.
- Desktop exports include CSV, Excel, and portable game archives. Account JSON export is separate and is not a complete application backup.
- Guest mode can upload observation data after the data notice is accepted; guest notes remain local. See the [privacy policy](docs/privacy-policy.md) for data handling.

## Get MDLogger

- [Desktop downloads](https://github.com/dusten45/MDLogger/releases): Windows x64 installer and Linux x86_64 Flatpak bundles. A Windows-only release does not replace the Linux bundle.
- [Web application](https://mdlogger.hhajae.com/): browser access and PWA installation.

Windows installer editions from v2.1.0 support automatic updates. Versions before v2.1.0 require manual installation.

Update signatures do not replace Windows Authenticode signing: administrator approval or SmartScreen warnings may still appear. Linux updates remain manual; no MDLogger automatic-update Flatpak remote is configured. See [update verification limits](docs/release.md#업데이트와-검증).

## Run from source

For the desktop app, install `uv` and run from the repository root:

```sh
uv sync --locked --group dev
uv run mdlogger
```

Use the Python version in [`.python-version`](.python-version); [`pyproject.toml`](pyproject.toml) defines the supported range. The desktop app stores records in the user's OS data directory, not in the checkout. Set `MDLOGGER_DATA_DIR` to a disposable directory when trying changes. This separates local data but does **not** disable network access. Desktop guest recording does not require a Supabase project; for account features see [backend setup](docs/backend.md) and [`.env.example`](.env.example).

For the browser app, use the Node version in [`web/.nvmrc`](web/.nvmrc) and follow the [web quick start](docs/web.md). It uses its own settings in `web/`, not the desktop `.env`.

## Repository guide

| Area | What lives there |
| --- | --- |
| [`src/mdlogger/`](src/mdlogger/) | PySide6 desktop UI, SQLite profiles, account and sync logic, exports and updater. [`_version.py`](src/mdlogger/_version.py) is the desktop version source. |
| [`web/`](web/) | React/TypeScript web client, PWA assets, web development and deployment commands. |
| [`supabase/`](supabase/) | Database migrations, access policies, RPCs and Edge Functions shared by the clients. |
| [`tests/`](tests/) and [CI](.github/workflows/ci.yml) | Desktop regression tests (`uv run python -m unittest discover -s tests`) and the checks run for both clients. |
| [`docs/release.md`](docs/release.md) | Desktop packaging, signing, license checks and release verification. |

For data handling, see the [privacy policy](docs/privacy-policy.md) and [terms of service](docs/terms-of-service.md). For distribution, see the [third-party notices](THIRD_PARTY_NOTICES.md), [desktop package licenses](licenses/desktop/package-licenses.md) and [source information](licenses/sources/desktop-source-offer.md).

## Disclaimer

**MDLogger is an unofficial match logging and analytics tool for Yu-Gi-Oh! MASTER DUEL. It is not affiliated with, endorsed by, sponsored by, or approved by KONAMI or the relevant rights holders. Rights in Yu-Gi-Oh! MASTER DUEL and related names, marks, and game assets belong to their respective rights holders.**

## License

This project is licensed under the GNU General Public License v3.0 or later (GPL-3.0-or-later). See [LICENSE](LICENSE) for details.
