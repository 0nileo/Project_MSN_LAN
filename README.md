# Project MSN LAN

[Español](README.es.md) · [Architecture](ARCHITECTURE.md) · [Changelog](CHANGELOG.md)

A Windows desktop messenger for a private local network. One PC hosts the server. People on the LAN can chat in separate windows, leave messages for offline contacts and reply from a notification. Once installed, the system works without Internet access. The interface is in Spanish.

This is a personal portfolio project. The source is intended for public review. This revision is offered without an open-source license. Third-party components retain [their own terms](THIRD_PARTY_NOTICES.md).

| Contacts and presence | Quick Reply |
| --- | --- |
| ![Luna's contacts grouped by project with two unread messages from Sol](docs/screenshots/contacts.png) | ![Sol asks to test offline and Luna drafts a reply](docs/screenshots/quick-reply.png) |

Both screenshots show the Qt client with fictional accounts and messages.

## What it does

- Invitation-only registration, revocable sessions, profiles, avatars and private contact groups.
- One-to-one conversations with typing indicators, formatted text, nudges and a custom notification effect. Availability settings control interruptions.
- The Anime Retro picker features 16 original emoticons generated with AI for this project.
- Paginated history, private unread counts and automatic reconnection. The server checks message identifiers to prevent duplicate sends during retries.
- Local administration for invitations, retention, backups and recovery.

## How it works

The [PySide6 client](client/) uses Qt Widgets and a Model–View–Presenter design. Signals and slots connect views to asynchronous networking. HTTPS handles account actions, media and history. A secure WebSocket carries messages and presence updates.

The [FastAPI server](server/) runs as a single Uvicorn worker. It validates requests with Pydantic, hashes passwords with Argon2id and commits messages to SQLite before acknowledging them. SQLite runs in WAL mode on local disk. Avatars are stored separately. See the [architecture decisions](docs/adr/) and [shared code](shared/).

**Scope and limitations** — Windows x64, one server per database and one active session per account. Groups organize contacts. Chats have two participants. TLS protects traffic in transit. There is no end-to-end encryption. Anyone with sufficient disk access can read stored messages. The default retention period is 30 days, including unread messages. Protect backups, which can retain expired messages.

## Install from source

Use CPython 3.14.8 x64 and PowerShell in a fresh checkout on each development PC. Package downloads require network access. The [lockfile](pylock.toml) includes runtime, desktop, test and build dependencies for this platform.

~~~powershell
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install pip==26.3.1
.\.venv\Scripts\python.exe -m pip install --only-binary=:all: --no-deps -r pylock.toml
.\.venv\Scripts\python.exe -m pip check
~~~

## Run on a private LAN

1. Choose a stable private IPv4 address and an available port. Restrict access to the private subnet. Never forward the port to the Internet. For one PC only, use `127.0.0.1` throughout.
2. Prepare a trusted local CA and a PEM server certificate with the exact IP in its subject alternative name. Restrict access to the unencrypted PEM server key. Keep the CA private key separate. Launch the admin panel on the host.

~~~powershell
.\.venv\Scripts\python.exe -m server.admin
~~~

3. Create a database in a private local folder outside the checkout. Select the certificate and server key, enter the address and port, then click **Iniciar servidor**. Create one invitation per account with **Crear invitación**.
4. In a second terminal, export the connection profile using the **public CA certificate**. Replace the example address, port and path. Choose a new output file for each export.

~~~powershell
.\.venv\Scripts\python.exe -m client.profile --host 192.168.1.10 --port 8443 --ca certs/ca.pem --output conexion.json
~~~

5. Transfer the profile through a trusted channel and send invitations privately. On each PC run `.\.venv\Scripts\python.exe -m client`. Choose **Importar conexión**, confirm the SHA-256 fingerprint with the administrator through another channel, then **Crear una cuenta**. Sign in with different accounts and double-click a contact. Keep TLS verification enabled.

See [Windows operations and recovery](START_HERE.md) for tray behavior, backups and restoration.

## Verify and build

TLS tests use OpenSSL from PATH or the standard Git for Windows installation. Run in a separate PowerShell session.

~~~powershell
$env:QT_QPA_PLATFORM = "offscreen"
.\.venv\Scripts\python.exe -m pytest -q --tb=short
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m ruff format --check .
Remove-Item Env:QT_QPA_PLATFORM
~~~

For a local build, run `.\.venv\Scripts\python.exe tools/build_windows.py`. PyInstaller builds two folders under `dist/MSN-LAN-vX.Y.Z` and checks both entry points. Keep each folder intact, including `_internal`. Existing versions are never overwritten.

**Development status** — [v0.2.0](docs/VERSIONING.md) is an experimental portfolio version for source review and local testing. Public Windows binaries are deferred. Full offline testing on two physical PCs and LAN performance measurements [remain open](TESTING.md). Local tests cannot establish those results.

## Development process

The human product owner defines requirements, reviews the work and controls release decisions. OpenAI Codex assisted with implementation, debugging, automated tests and documentation. [Development reports](docs/PROGRESS.md) record evidence and pending manual checks. Technical completion does not imply human sign-off.
