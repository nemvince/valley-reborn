# Valley Reborn DNS

A small local DNS server with a Qt desktop UI. Add `A`/`AAAA`/`CNAME`/`TXT`/`MX`/`NS`/`SRV`/`CAA`/`PTR` records, forward unknown lookups to an
upstream resolver, and switch between light/dark/system theme. Answers UDP
queries on port 53 from a per-user JSON config. Theme, upstream resolver, listen
port and answer TTL live in the Settings dialog.

Runs on Windows, macOS and Linux. The Windows-only firewall rule check is
skipped elsewhere.

## Origin

Behaviourally reconstructed from the Nuitka `--onefile` build
`ValleyReborn.exe` (SHA-256
`f5e63ff00e3db29cbd9a4096ff8992a27966f4fb8e5d4150424d3d3d6e1d662a`).
`theme.py` is byte-for-byte from the binary; the app logic was rebuilt from the
native code. See the original recovery notes for details.

## Setup

Tools (Python and uv) are pinned in `mise.toml`:

```sh
mise install
uv sync
```

Without mise, install [uv](https://docs.astral.sh/uv/) and run `uv sync`; uv
fetches the right Python version.

## Run

```sh
uv run valley-reborn
```

or `uv run python -m valleyreborn`.

Port 53 needs privileges on Linux and macOS:

```sh
sudo uv run valley-reborn
# or grant the interpreter the capability once:
sudo setcap cap_net_bind_service=+ep "$(readlink -f "$(uv run which python)")"
```

On Windows the app asks before adding an inbound firewall rule; allow the
firewall prompt if you skip it. On Linux, stop or reconfigure
`systemd-resolved` if port 53 is already in use.

## Config

| Platform | Location |
| --- | --- |
| Windows | `%APPDATA%\valleyreborn.json` |
| macOS | `~/Library/Preferences/ValleyReborn/valleyreborn.json` |
| Linux | `$XDG_CONFIG_HOME/ValleyReborn/valleyreborn.json` (usually `~/.config/ValleyReborn/`) |

## Test

```sh
uv run pytest
```

## Lint and format

[ruff](https://docs.astral.sh/ruff/) handles both; settings are in `pyproject.toml`.

```sh
mise run lint     # uv run ruff check --fix .
mise run format   # uv run ruff format .
```

## Build a standalone binary

```sh
mise run build   # or: uv run pyinstaller --onefile --windowed --name ValleyReborn --paths src src/valleyreborn/__main__.py
```

The result is in `dist/` (`ValleyReborn` or `ValleyReborn.exe`).

## Release

The version lives in `src/valleyreborn/__init__.py` and is shown in the app
title, status bar and About dialog. Bump it before tagging; CI rejects a tag
that does not match. Push a new `v*` tag, and CI runs the tests on all three
platforms, builds a standalone binary on each, and publishes them to a GitHub
Release:

```sh
git tag v0.1.0
git push origin v0.1.0
```

macOS builds are unsigned, so Gatekeeper shows a warning on first launch
(Right-click → Open). Downloaded Linux/macOS binaries may need `chmod +x`.
