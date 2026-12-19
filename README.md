# SC Telemetry

A companion app for Star Citizen. It shows your character's and ship's live state and has buttons to control them, using the game's own local telemetry API.

> Unofficial and independent: not affiliated with, endorsed or supported by Cloud Imperium Games or RSI. It uses the game's telemetry service, which Cloud Imperium documents in the [Star Citizen SDK](https://github.com/cig-oss/starcitizen-sdk). The service can change with any game patch.

## What it does

- **Live telemetry**, about 19 updates a second:
  - **Location:** system, body and place names, jurisdiction, armistice zone, quantum travel destination, distance and ETA (names only: the game sends no coordinates)
  - **Tracked contract:** title, giver, current objective, progress
  - **Character:** health, oxygen, hunger, thirst, body temperature, heart rate, aUEC balance, CrimeStat, operator mode
  - **Environment**
  - **Ship:** health, shields per face, power, the 10 warning lights, doors, master mode
  - **Flight instruments:** speed, altitude, heading, fuel, G-meter, boost, gear, VTOL
  - **Flight assist** status
  - **Weapons:** each weapon's state, countermeasures
  - **Force feedback**
  - **Event log:** spawn, death, seat changes
  - **Game:** FPS, GPU time, VRAM, ping, server FPS, shard
- **Controls:** buttons for the actions the game exposes (191 in 5.0.205):
  - mobiGlas, flashlight, lights, doors, power
  - landing gear, VTOL, decoupled, G-safe, NAV/SCM, operator modes
  - quantum drive, radar ping, ATC, docking, hailing, emotes
  - scanning, mining, salvage, head tracking and VR
  - a search box over all of them
  - Buttons light up when that function is on. Eject, emergency exit and self-destruct must be held for 1.5 s.
- **One-click setup:** the app turns telemetry and game actions on in the game's `user.cfg` for LIVE or PTU and keeps a backup.
- **Updates itself** from GitHub Releases, checking the installer's SHA-256 checksum before running it.

## Install

1. Download `sc-telemetry-setup.exe` from the [latest release](https://github.com/city028/sc-telemetry/releases/latest) and run it. It installs for your user only, with no admin prompt. Windows SmartScreen may warn about an unknown publisher, because the installer is not code-signed.
2. Start **SC Telemetry**. If it says *telemetry off*, click **Enable for LIVE** (or PTU). If you used version 0.2.0 or older and the buttons do nothing, open Settings and click **Enable** again.
3. Start, or restart, Star Citizen.
4. The app connects by itself. Since 5.0.205 the game asks for a passphrase, which the app reads from the game's own settings file. If that fails, the app asks for it: in Star Citizen open **Options > Comms, FOIP, VR & Head Tracking** and copy the **Game Telemetry Passphrase**.

To turn it on by hand, set **Game Telemetry** and **Game Telemetry Actions** to Yes in that same options tab, or add these lines to `StarCitizen\LIVE\user.cfg` (or `PTU\user.cfg`) and restart the game:

```
server.game.telemetry.enabled = 1
server.game.telemetry.trigger.actions.enabled = 1
```

The second line lets the buttons send actions; leave it out for a display only. The performance values in the Game panel also need **Game Telemetry Debug Info** set to Yes.

## Limits

- Location is names only: the game sends no coordinates.
- While seated, the game refuses player actions such as mobiGlas and Starmap.
- The app shows only what the game sends, and only while its telemetry is on.

## Privacy and data

- **What it reads:** the telemetry listed above, from the game on your own PC, and the telemetry passphrase from the game's settings file (`user\client\0\Profiles\default\attributes.xml` in the LIVE or PTU folder).
- **What it changes:** only the game's `user.cfg`, when you click Enable. It sends a game action only when you press a button.
- **What leaves your PC:** no telemetry and no passphrase. The app's only internet access is to GitHub, to check for a new version and download it. You can turn the check off in Settings.
- **What it stores:** your settings, including a passphrase you typed in yourself, and a log, in `%LocalAppData%\SC Telemetry`. Telemetry is not saved. Delete that folder to remove them.

## Support and privacy contact

Report problems and ask privacy questions in the [issue tracker](https://github.com/city028/sc-telemetry/issues). It is public: do not post your passphrase.

## How it works

With the setting on, the game runs a gRPC server on `127.0.0.1:2942`: unencrypted, protected by the passphrase, and by default reachable only from the same PC. The service is `sc.game.telemetry.v1.GameTelemetryService`, with three methods:

| Method | Does |
| --- | --- |
| `TelemetryStream` | Streams game-state frames |
| `ListTriggerableActions` | Lists action names, categories, and whether each can be held |
| `TriggerGameAction` | Performs an action, optionally held for `hold_ms` |

The schema in [`proto/`](proto/) was decoded from the definitions built into `StarCitizen.exe`, and matches the one in the [Star Citizen SDK](https://github.com/cig-oss/starcitizen-sdk). The full write-up is in [DOCS/Star Citizen Local Telemetry API.md](DOCS/Star%20Citizen%20Local%20Telemetry%20API.md).

While telemetry is on, **any program on your PC that has the passphrase** can read this data and, with actions on, trigger them, including self-destruct.

## Build from source

Needs Python 3.12+ and [Inno Setup](https://jrsoftware.org/isinfo.php) (`winget install JRSoftware.InnoSetup`).

```
pip install -r requirements.txt
python -m app                 # run from source
python -m pytest              # tests
powershell -NoProfile -ExecutionPolicy Bypass -File build.ps1    # dist\sc-telemetry-setup.exe
```

To release: bump `VERSION` in `app/updater.py`, run `build.ps1`, then create a GitHub release tagged `vX.Y.Z` with `dist\sc-telemetry-setup.exe` attached. Installed copies offer it as an update.

## Layout

| Path | What |
| --- | --- |
| `app/` | The program: `main.py` (window), `api.py` (calls from the page), `telemetry.py` (gRPC client), `gamecfg.py` (game folder and `user.cfg`), `settings.py`, `updater.py` |
| `ui/index.html` | The window's page |
| `proto/` | API schema: `.proto` text and the raw descriptors the app loads |
| `tests/` | pytest, including a fake game server |
| `installer/`, `sc_telemetry.spec`, `build.ps1` | Packaging |
| `tools/` | Node.js tools used to find the API: command-line client, browser dashboard, descriptor extraction |
| `design/mockup.html` | Clickable design mockup on made-up data |
| `DOCS/` | Findings write-up and the implementation plan |

## License

MIT, see [LICENSE](LICENSE). Tools that connect to Star Citizen also fall under Cloud Imperium's [Developer Terms](https://github.com/cig-oss/starcitizen-sdk/blob/main/LICENSE): free of charge, and every action started by the player.
