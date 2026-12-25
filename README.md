# MDLogger

An unofficial match logging and analytics tool for Yu-Gi-Oh! MASTER DUEL, with Korean, English, and Japanese interfaces.

- Record ranked, rating, and event matches; view personal results and statistics.
- The desktop app keeps guest and account records in separate local databases. Registered accounts support cross-device synchronization and conflict resolution.
- The web/PWA requires an account and a network connection for match operations. Installing the PWA does not enable offline match storage.
- The display language is stored on each device or browser, not in the account. The desktop app applies language changes on restart; the web app applies them immediately.
- Desktop exports include CSV, Excel, and portable game archives. Account JSON export is separate and is not a complete application backup.
- Guest mode can upload observation data after the data notice is accepted; guest notes remain local. See the [privacy policy](docs/privacy-policy.md) for data handling.

## Get MDLogger

- **[Windows x64 installer](https://github.com/dusten45/MDLogger/releases/latest)** — Download `MDLoggerSetup-<version>.exe` from the latest release. Starting with v2.1.0, the installed app checks for updates and asks before downloading and installing them. Earlier versions require a manual installation.
- **[Web app and PWA](https://mdlogger.hhajae.com/)** — Use MDLogger in a browser or install the PWA. Match operations require an account and an internet connection.

Official desktop releases are Windows x64 only. We no longer publish Linux Flatpak bundles. The [Flatpak build files](flatpak/) remain available for local builds. Existing Linux installations and local records are unaffected by this distribution change.

The Windows updater verifies a signed manifest. Windows may still request administrator approval or display a SmartScreen warning. See [update verification limits](docs/release.md#업데이트와-검증).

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
| [`docs/i18n.md`](docs/i18n.md) | How to translate both clients, add a language and keep saved data compatible. |
| [`supabase/`](supabase/) | Database migrations, access policies, RPCs and Edge Functions shared by the clients. |
| [`tests/`](tests/) and [CI](.github/workflows/ci.yml) | Desktop regression tests (`uv run python -m unittest discover -s tests`) and the checks run for both clients. |
| [`docs/release.md`](docs/release.md) | Windows release workflow, signing, license checks and verification before and after publication. |

For data handling, see the [privacy policy](docs/privacy-policy.md) and [terms of service](docs/terms-of-service.md). For distribution, see the [third-party notices](THIRD_PARTY_NOTICES.md), [desktop package licenses](licenses/desktop/package-licenses.md) and [source information](licenses/sources/desktop-source-offer.md).

## Disclaimer

**MDLogger is an unofficial match logging and analytics tool for Yu-Gi-Oh! MASTER DUEL. It is not affiliated with, endorsed by, sponsored by, or approved by KONAMI or the relevant rights holders. Rights in Yu-Gi-Oh! MASTER DUEL and related names, marks, and game assets belong to their respective rights holders.**

## License

This project is licensed under the GNU General Public License v3.0 or later (GPL-3.0-or-later). See [LICENSE](LICENSE) for details.
