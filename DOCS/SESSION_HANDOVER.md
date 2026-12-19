# Session handover

Last session: 2026-12-19.

## 2026-12-19: v0.2.0 and v0.2.1

- **0.2.0:** the passphrase is read from the game's `attributes.xml` (it is not in Game.log); the entered one is the fallback. Tested against the running LIVE game.
- Cloud Imperium published the Star Citizen SDK and the StarDeck plugin on 18 Dec. Our schema matches theirs.
- **0.2.1:** Enable also sets `server.game.telemetry.trigger.actions.enabled`; the tracked contract stays visible between changes; README has limits, data use and a contact, as the Developer Terms ask.
- Not verified in game for 0.2.1: the "game actions are off" message and the contract panel (tested only against the fake game server).

## 2026-12-18: PTU 5.0.205 passphrase and new fields (branch `claude/project-thread-43xtu4`)

- The game now needs `authorization: Bearer <passphrase>` on every call. The app sends it from a new `passphrase` setting (Settings, or the banner shown on `UNAUTHENTICATED`). It is stored only in `%LocalAppData%\SC Telemetry\settings.json`, never in git.
- `proto/` re-extracted from PTU 5.0.205 (build 13461600): stream field 1 is `header`, field 9 is `game`; new location, quantum travel, tracked contract, operator mode, CrimeStat and player name. `actions.json` has the 191 actions.
- UI: new Location, Tracked contract and Game panels; Scanning, Mining, Salvage and Head tracking groups; Helmet and Inventory in Player.
- No blueprint data and no x,y,z coordinates exist in the local API (schema or actions); location is names only. The passphrase survives game restarts.
- Jerry ran the branch from source (`python -m app` in `D:\projects\sc-telemetry`) against PTU and it works. The installed v0.1.0 cannot connect to PTU 5.0.205.
- [PR 1](https://github.com/city028/sc-telemetry/pull/1) merged into `main` (7f22c37). Release on hold at Jerry's request: another game update is expected; check the schema again first.
- Verified: 20 pytest tests; the Python client against the running PTU game (wrong passphrase gives `unauthenticated`, right one streams header, actor with location, and game frames; 191 actions; flashlight toggled); the page in a browser with a live frame. Not verified: the packaged app window, quantum travel and contract data live.

## State

- **Releases:** https://github.com/city028/sc-telemetry/releases (public repo, branch `main`).
- Installed on this PC in `%LocalAppData%\Programs\SC Telemetry`. Settings and log are in `%LocalAppData%\SC Telemetry`.
- Local folder `Y:\sc-api` (NAS) is the repo. It needs a git `safe.directory` entry, which has been added.

## What was done

1. Found Star Citizen's local telemetry API: gRPC on `127.0.0.1:2942`, switched on by `server.game.telemetry.enabled = 1` in `user.cfg` (the console command does not work). Server reflection is off; the schema was extracted from `StarCitizen.exe` into `proto/`.
2. Built Node tools (`tools/`): a CLI client (`live.js`), a browser dashboard and the extraction scripts.
3. Wrote the findings doc (Claude Doc, exported to `DOCS/Star Citizen Local Telemetry API.md`).
4. Designed the app (`design/mockup.html`) and planned it (`DOCS/PLAN.md`).
5. Built the app (Python + pywebview + grpcio). Packaging, installer and updater follow SC Locator.
6. Fixed: Player and Emotes controls flashing (`classList.toggle` given `undefined`).
7. Changed: Player group dims while seated, because the game answers `MAP_INACTIVE` to player actions in a seat. Pop-ups explain the game's statuses in words.

## Verified

- 18 pytest tests pass, including a fake game server.
- Installer installs per user; the app connects to the live game; only one copy runs at a time.
- The release's SHA-256 digest matches the build; the updater reads the release correctly.
- Seated in an Anvil Arrow, vehicle frames arrive. `v_starmap` and `mobiglas` return `MAP_INACTIVE`.

## Not verified

- A real update (v0.1.0 → v0.1.1) on an installed copy.
- Ship panels and lit buttons against real ship data in detail.
- Whether Flashlight, Visor wipe and Emotes work while seated.

## Next steps

See [TODO.md](TODO.md).
