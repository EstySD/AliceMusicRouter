# Alice Music Router — Spotify and YouTube Music on Yandex Station Lite 2

[![Offline tests](https://github.com/EstySD/AliceMusicRouter/actions/workflows/test.yml/badge.svg?branch=main)](https://github.com/EstySD/AliceMusicRouter/actions/workflows/test.yml) · [MIT](LICENSE) · [Changelog](CHANGELOG.md)

[Русский](README.md) · [Dependencies](docs/DEPENDENCIES.md) · [Security](SECURITY.md)

Ask Alice to play a song in Russian, select the speaker in Spotify Connect, or use the [local web panel](#local-controls). The router runs on a rooted Yandex Station Lite 2 (ARM64, `yandex,plum`). It prefers Spotify when signed in and reachable.

## How song search works

If a local Spotify track search has no match, the router checks YouTube Music songs and announces a miss. Video search is disabled. When Spotify is offline, native Alice keeps the request until YouTube Music confirms playback. Explicit Yandex requests stay native.

**Developer preview 0.1.0-beta.3.** The new installer has not completed a fresh hardware installation test. Do not use on an existing setup. The project is independent of Spotify, Google and Yandex.

## Getting started

You need root ADB access, Spotify Premium, a Soloist key, a Spotify Web API app and your own Hysteria 2 server. Check the [installation requirements](docs/INSTALL.md) before building.

Use Python 3.14, Git, PowerShell 7, Go, LLVM/LLD and Android Platform Tools. Set `LLVM_BIN` to the compiler directory. Start with `python amr.py plan`. Run `python amr.py build --fetch` to download pinned dependencies and build a private ARM64 package. Never publish that package. See [installation commands](docs/INSTALL.md).

Select an explicit ADB serial. Run `check` before `install`. Supply a private LAN CIDR and an external Hysteria 2 JSON profile with verified TLS. Enter your own Soloist and Spotify application credentials locally. Changes require `--apply`. Start the service separately after installation and after every reboot. The installer does not enable boot hooks. Stop and remove only installations bearing this project's marker. Reboot after removal to clear the transient firewall rules.

Spotify requests use a local proxy. YouTube metadata queries go to Google. Device logs and session files can contain private information. Never attach credentials, raw logs or the working directory to issues.

## Local controls

Ask Alice in Russian for the current song or artist during Spotify playback. For browser controls, connect the speaker with ADB and set `ALICE_SERIAL` to its identifier from `adb devices`. Run `python scripts/panel.py` from the repository root. The panel at http://127.0.0.1:18764 provides search, volume, transport and playback status. Keep the port local. Stop the process with Ctrl+C.
