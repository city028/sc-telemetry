# Star Citizen Local Telemetry API: Findings

Nov 22, 2026 · CityGamer · updated Dec 19, 2026 for 5.0.205

> Cloud Imperium published official documentation on 18 Dec 2026: the [Star Citizen SDK](https://github.com/cig-oss/starcitizen-sdk). Its schema is identical to the one recovered here. Where the two differ, follow the SDK.

## Overview

The Star Citizen client has a local API. It is off by default. When switched on, the game runs a gRPC server on `127.0.0.1:2942`. That server streams live character and ship state at about 19 updates per second, and it can trigger 191 in-game actions on request. Since PTU 5.0.205 (Dec 2026) every call needs a passphrase, and the stream also carries location, quantum travel, tracked contract and game performance data.

The API appears to be built for sim hardware and companion apps. The game log tags it `[Haptic]`, and the stream includes a force-feedback frame for sticks. It enables dashboards, button boxes, motion rigs and stream overlays without screen-scraping or key-press macros.

| Item | Value |
| --- | --- |
| How to enable | `server.game.telemetry.enabled = 1` in `user.cfg`, plus `server.game.telemetry.trigger.actions.enabled = 1` for actions, then restart the game; or the in-game options under Comms, FOIP, VR & Head Tracking |
| Endpoint | `127.0.0.1:2942`, TCP, reachable only from the same PC |
| Protocol | gRPC over plain HTTP/2, no TLS; since PTU 5.0.205 every call needs `authorization: Bearer <passphrase>` |
| Service | `sc.game.telemetry.v1.GameTelemetryService` |
| Methods | 3: `TelemetryStream`, `ListTriggerableActions`, `TriggerGameAction` |
| Stream rate observed | About 19 messages per second |
| Triggerable actions | 191, in 17 categories (112 in 11 before Dec 2026) |
| Self-description (reflection) | Disabled; the full schema was recovered from the game executable |
| Builds tested | PTU 13248297 (22 Nov 2026); PTU 5.0.205.26720, build 13461600 (18 Dec 2026) |

All three methods were tested against a running game. The stream and the action list work; triggering `toggle_flashlight` turned the flashlight on in game.

## Changes in PTU 5.0.205 (18 Dec 2026)

Tested on PTU 5.0.205.26720 (build 13461600). The descriptors were extracted again from `StarCitizen.exe` (`types.proto` is now 10,971 bytes, `api.proto` 1,742 bytes) and every live response decoded cleanly against them.

- **Passphrase.** Every call without the gRPC metadata `authorization: Bearer <passphrase>` fails with `UNAUTHENTICATED` (status 16) and the message "Missing or wrong telemetry passphrase. Send 'authorization: Bearer <passphrase>'." The passphrase is shown in game under Settings, Game Telemetry Passphrase (three words joined by dashes), with a button to regenerate it. `Game.log` logs `<GameTelemetry> New telemetry passphrase made` when one is created, without the value; that is in `user\client\0\Profiles\default\attributes.xml` in the channel folder, attribute `GameTelemetryPassphrase` (LIVE and PTU differ). It stays the same across game restarts (checked 18 Dec 2026; the line was not logged again) until regenerated. The log still says `Secured: False`: there is no TLS.
- **Stream field 1, `header`** (`FrameHeader`): `sequence` (uint64, counts every frame the game produced; jumps between messages show frames this client did not get) and `game_time_unix_ms` (int64, wall-clock time of the frame).
- **Stream field 9, `game`** (`GameFrame`): game `state` (`FRONT_END`, `LOADING`, `IN_GAME`), `menu_open`, `game_mode` (seen: `SC_Default`) and `debug`: client FPS and frame, main-thread, render-thread and GPU times; VRAM used and budget; ping, packet loss and bandwidth; server FPS and frame times; `universe_time_unix_ms`; `shard_id` (seen: `ptu_use1b_13459838_010`) and `shard_name`.
- **Location, `actor.state.location`** (`ActorLocation`): `hierarchy`, a list of `{id, display_name}` from the system down to the current place; `jurisdiction` `{id, display_name}`; `armistice_zone` (bool). Seen: `Nyx System › Nyx › People's Service Station Lambda`, jurisdiction `Ungoverned` (`UnclaimedSpace`), later `People's Alliance` with `armistice_zone` true. There are **no coordinates**: location is names only.
- **Quantum travel, `vehicle.state.quantum_travel`** (`VehicleQuantumTravel`): `state` (`OFF`, `IDLE`, `ALIGNING`, `TRAVELING`, `COOLDOWN`), `spool_ratio`, `calibration_ratio`, `destination` `{id, display_name}`, `eta_seconds`, `remaining_distance_m` (double). From the schema; not yet seen live.
- **Other new actor fields:** `operator_mode` (`INACTIVE`, `FLIGHT`, `COMBAT`, `TURRET`, `MISSILE`, `SCANNING`, `MINING`, `QUANTUM_NAVIGATION`, `REFUEL`, `SALVAGE`), `tracked_contract` (`revision`, and `details`: `contract_id`, `title`, `giver_name`, `current_objective.text`, `objectives_completed`, `objectives_total`, `ends_at_unix_ms`), `crime_stat` (uint32) and `player_name` (the handle).
- **Now optional** (absent rather than 0 when unknown): `quantum_fuel`, `altitude`, `vehicle.state.health`.
- **Blueprints: none.** Neither the stream schema nor the action list has anything about blueprints or crafting. `StarCitizen.exe` does contain a `BlueprintLibraryService` with `QueryBlueprintEntries`, but that is the game's online backend service (TLS to Cloud Imperium), not this local API.
- **Actions:** 191 in 17 categories, see [Triggerable actions](#triggerable-actions). New categories: `spaceship_salvage` (16), `spaceship_mining` (6), `spaceship_scanning` (3), `player_input_optical_tracking` (7), `player_choice` (1, `pc_pit_inventory`). Holdable actions are now `v_invoke_ping`, `v_scanning_trigger_scan`, `v_ifcs_speed_limiter_up`, `v_ifcs_speed_limiter_down` and `foip_viewownplayer`.

## Quick start

Two config lines and a restart turn the API on; the log confirms it.

1. Create or edit `user.cfg` in the game channel folder (for example `...\StarCitizen\PTU\user.cfg`) and add:

   ```
   server.game.telemetry.enabled = 1
   server.game.telemetry.trigger.actions.enabled = 1
   ```
2. Start the game. Setting it in the in-game console did not start the server in testing; it appears to be read only at startup.
3. Check `Game.log` in the same folder for these lines:

   ```
   [User CFG ] server.game.telemetry.enabled=true
   <Register Service> Service 'sc.game.telemetry.v1.GameTelemetryService' registered
      Endpoint '127.0.0.1:2942' Secured: False
   <GameTelemetry> Local services server is running on 127.0.0.1:2942
   ```
4. Copy the passphrase from the game's settings (Game Telemetry Passphrase). Send it on every call as the metadata `authorization: Bearer <passphrase>`; the tools below read it from the environment variable `SC_TELEMETRY_PASSPHRASE`.
5. Connect any gRPC client to `127.0.0.1:2942` (plaintext) using the `.proto` files in the appendix. Or use the tools from this investigation (Node.js, no packages needed):

   ```
   node tools/live.js proto list
   node tools/live.js proto stream 10
   node tools/live.js proto trigger toggle_flashlight
   node tools/dashboard.js        (then open http://localhost:8088)
   ```

## How it was found

Port scanning was a dead end. The game log named the endpoint, and the schema came from the game executable.

1. **Port scan.** With the console variable set, a scan showed TCP ports 28198, 50159 and 63291. None was the API. Port 28198 belongs to the Elgato Stream Deck software. The other two were short-lived outbound connections that had already closed.
2. **Game sockets.** The game's own listeners (for example TCP 31318) accept connections but do not answer HTTP, WebSocket or TLS. They carry other, binary game traffic.
3. **Console vs. config.** Setting `server.game.telemetry.enabled 1` in the console left no trace in `Game.log` and opened no port. Adding the line to `user.cfg` and restarting did: the log then showed the service registering on `127.0.0.1:2942`.
4. **Reflection.** gRPC servers can describe their own methods (server reflection). This server answers `UNIMPLEMENTED` (status 12) to both reflection versions, so it cannot be queried for its schema.
5. **Schema from the executable.** gRPC/protobuf programs embed their compiled `.proto` definitions. `StarCitizen.exe` contains `sc/game/telemetry/v1/types.proto` (7,869 bytes) and `sc/game/telemetry/v1/api.proto` (1,650 bytes). Both were extracted byte for byte and decoded back into `.proto` text (appendix). The method paths also appear as plain strings, for example `/sc.game.telemetry.v1.GameTelemetryService/TelemetryStream`.
6. **Live test.** A small client built from that schema called all three methods against the running game. Every response decoded cleanly against the recovered schema.

## Transport and security

The API is plain gRPC without TLS, reachable only from the PC running the game. Since PTU 5.0.205 it needs a passphrase.

- **Transport:** gRPC over HTTP/2 without TLS ("h2c", prior knowledge). The log states `Secured: False`.
- **Binding:** `127.0.0.1` only. Other machines on the network cannot connect unless something on the PC forwards the port.
- **Authentication:** since PTU 5.0.205, a passphrase sent as `authorization: Bearer <passphrase>` on every call; without it every call fails with `UNAUTHENTICATED`. Before that there was none. The passphrase travels in clear text over the loopback connection.
- **Browsers:** a web page cannot call it directly, because browsers do not expose raw HTTP/2 trailers. A small local bridge is needed (see Tooling).
- **Game-side limits:** `TriggerGameAction` can return `RATE_LIMITED`, `FILTERED` and `MAP_INACTIVE`. This suggests the game throttles and filters actions, but the exact limits were not measured.

The same gRPC stack (version 1.49.2) carries the game's online services (login, analytics, presence and others). Those go to Cloud Imperium servers over TLS on port 443 and are separate from this local API.

## Service and methods

`sc.game.telemetry.v1.GameTelemetryService` has three methods: one streams data, two handle actions.

| Method | Request | Response | What it does | Tested |
| --- | --- | --- | --- | --- |
| `TelemetryStream` | `TelemetryStreamRequest` (empty) | stream of `TelemetryStreamResponse` | Pushes live game-state frames until the client disconnects | Yes, about 19 messages/s |
| `ListTriggerableActions` | `ListTriggerableActionsRequest` (empty) | `ListTriggerableActionsResponse` | Returns every action name with its category and whether it can be held | Yes, 112 actions |
| `TriggerGameAction` | `TriggerGameActionRequest` (`action_name`, optional `hold_ms`) | `TriggerGameActionResponse` (`status`, `message`) | Performs one action in game, optionally held for `hold_ms` milliseconds | Yes, see below |

In testing, the gRPC call returned `OK` even for an unknown action name; the result of an action is in the response's `status` field.

| `TriggerGameActionStatus` | Meaning (from the name) | Seen in testing |
| --- | --- | --- |
| `OK` | Action performed | Yes: `toggle_flashlight` turned the flashlight on |
| `UNKNOWN_ACTION` | Name not in the action list | Yes: a made-up name |
| `MAP_INACTIVE` | The action's control set is not active (for example a ship action while on foot) | No |
| `RATE_LIMITED` | Too many requests | No |
| `FAILED` | Action could not be performed | No |
| `HOLD_NOT_ALLOWED` | `hold_ms` given for an action that cannot be held | No |
| `FILTERED` | Action blocked by the game | No |

Each status name has the prefix `TRIGGER_GAME_ACTION_STATUS_`, left out above. The meanings of statuses not seen in testing are inferred from their names.

## Telemetry stream data

Each stream message is a `TelemetryStreamResponse` holding a header and up to seven frames: actor, vehicle, weapons, events, force feedback, turret and (since Dec 2026) game. While on foot, each message carried only the actor frame (97 bytes). The schema uses proto3, so a field that is zero, false or empty is left out of the message.

| Frame (field no.) | Main contents |
| --- | --- |
| `actor` (6) | Vitals, locomotion state, crew role, seat, aUEC balance, environment |
| `vehicle` (3) | Ship identity, health, shields, power, warning lights, doors, flight state, settings and instruments |
| `weapons` (4) | Weapon group, each weapon's state, countermeasures, weapon HUD settings |
| `events` (5) | List of game events since the last message |
| `force_feedback` (7) | Stick resistance and damping per axis, gunfire, stick shaker |
| `turret` (8) | Turret light amplification on or off |
| `header` (1) | Since Dec 2026: frame sequence number and time |
| `game` (9) | Since Dec 2026: game state, menu, mode, performance, network, shard |

### Field reference

| Path | Type | Notes |
| --- | --- | --- |
| `actor.vitals.health`, `oxygen`, `hunger`, `thirst`, `body_temperature` | Gauge (`current`, `max`) | Observed: health 100/100, oxygen 1/1, body temperature 36.5 |
| `actor.vitals.heart_rate`, `gravity`, `pressure` | float | Observed about 59, 1.0, 1.0 |
| `actor.vitals.intoxication_level` | int32 |  |
| `actor.state.locomotion` | enum | `ON_FOOT`, `EVA`, `SEATED` |
| `actor.state.crew_role` | enum | `PILOT`, `GUNNER`, `CREW` |
| `actor.state.seat_name` | string |  |
| `actor.state.uec_balance` | int64 | The character's aUEC balance |
| `actor.environment.external_temperature`, `ambient_radiation_rate` | float | Observed 21.0 and 0.0 |
| `actor.environment.breathable_atmosphere` | bool |  |
| `vehicle.state.name`, `class_name`, `manufacturer` | string |  |
| `vehicle.state.type` | enum | `SPACESHIP`, `GROUND`, `GRAVLEV`, `BOAT` |
| `vehicle.state.health` | float | Scale unknown |
| `vehicle.state.lights_enabled` | bool |  |
| `vehicle.state.doors` | open state, lock state | `OPENED` / `CLOSED`, `UNLOCKED` / `LOCKED` |
| `vehicle.state.shields` | `level` float, `faces` repeated float | One value per shield face |
| `vehicle.state.power` | 9 bools | Power plants, engines, weapons, coolers, life support, gravity generators, sensors, shield generators, shield emitters |
| `vehicle.state.annunciators` | 10 enums | `pwr`, `wpn`, `thr`, `shld`, `cool`, `qdrv`, `radr`, `prox`, `hit`, `misl`; each `NOMINAL`, `OFF`, `MINOR_ON`, `MINOR_FLASHING`, `MAJOR_ON` or `MAJOR_FLASHING` |
| `vehicle.state.master_mode` | `mode` enum, `spooled` bool | `NAVIGATION`, `SCM`, `STEALTH` |
| `vehicle.state.flight.state` | `is_landed`, `gear`, `vtol`, `transformation` | Deployment states: `RETRACTED`, `DEPLOYING`, `DEPLOYED`, `RETRACTING` |
| `vehicle.state.flight.instruments` | floats | `speed`, `altitude`, `radar_altitude`, `vertical_speed_indicator`, `heading`, `atmospheric_density`, `hydrogen_fuel`, `quantum_fuel`; units not confirmed |
| `vehicle.state.flight.instruments.g_meter` | Gauge |  |
| `vehicle.state.flight.instruments.boost` | `engaged`, `output`, `reserves`, `critical` |  |
| `vehicle.state.flight.settings` | 12 Availability (`enabled`, `active`) + 7 bools | Flight assist: coupled, ESP, gravity compensation, G-safe, cruise, speed limiter, proximity assist (and landing), stability, core, wind compensation, command behaviour; plus advanced HUD, course prediction and light amplification flags |
| `weapons.preset_index`, `preset_name` | uint32, string | Active weapon group |
| `weapons.weapons[]` | `name`, `is_powered`, `ready_to_fire`, `contained_in_preset` | One entry per weapon |
| `weapons.countermeasures[]` | `type`, `amount` | `DECOY` or `NOISE` |
| `weapons.settings` | 8 bools | Gimbals locked, staggered fire, precision lines, pip styles, magnified UI, fallback convergence distance |
| `events.events[].type` | enum | `ACTOR_SPAWN`, `ACTOR_DEAD`, `ACTOR_ENTER_SEAT`, `ACTOR_LEAVE_SEAT`, `ACTOR_RESPAWN`, `ACTOR_DOWNED` |
| `force_feedback.angular`, `linear` | x, y, z each with `resistance`, `damping` | For force-feedback sticks |
| `force_feedback.gunfire`, `stick_shaker` | float |  |
| `turret.light_amplification` | bool |  |
| `header.sequence`, `header.game_time_unix_ms` | uint64, int64 | Since Dec 2026: frame counter and wall-clock time in ms |
| `actor.state.location.hierarchy[]` | `id`, `display_name` | Since Dec 2026: system, then body or star, then place; names only, no coordinates |
| `actor.state.location.jurisdiction`, `armistice_zone` | `id`/`display_name`, bool | Since Dec 2026 |
| `actor.state.operator_mode` | enum | Since Dec 2026: `FLIGHT`, `COMBAT`, `TURRET`, `MISSILE`, `SCANNING`, `MINING`, `QUANTUM_NAVIGATION`, `REFUEL`, `SALVAGE`, `INACTIVE` |
| `actor.state.tracked_contract` | `revision`, `details` | Since Dec 2026: title, giver, current objective, objectives done / total, end time |
| `actor.state.crime_stat`, `player_name` | uint32, string | Since Dec 2026 |
| `vehicle.state.quantum_travel` | state, ratios, destination, ETA, distance | Since Dec 2026 |
| `game.state`, `menu_open`, `game_mode`, `debug` | see above | Since Dec 2026 (stream field 9) |

Enum values are shown without their type prefix (for example `ACTOR_LOCOMOTION_STATE_ON_FOOT` is shown as `ON_FOOT`). Only the actor frame has been seen with real data so far; the others are described from the schema.

## Triggerable actions

`ListTriggerableActions` returned 191 actions in 17 categories on PTU 5.0.205 (112 in 11 on the November build). Five can be held with `hold_ms` (marked holdable).

| Category | Count | Actions |
| --- | --- | --- |
| `spaceship_movement` | 51 | `v_atc_request`, `v_atc_loading_area_request`, `v_toggle_landing_system`, `v_deploy_landing_system`, `v_retract_landing_system`, `v_flight_advanced_hud_off`, `v_flight_advanced_hud_on`, `v_flight_advanced_hud_toggle`, `v_ifcs_toggle_gforce_safety`, `v_ifcs_gsafe_on`, `v_ifcs_gsafe_off`, `v_ifcs_command_off`, `v_ifcs_command_on`, `v_ifcs_command_toggle`, `v_ifcs_core_off`, `v_ifcs_core_on`, `v_ifcs_core_toggle`, `v_ifcs_gravity_compensation_off`, `v_ifcs_gravity_compensation_on`, `v_ifcs_gravity_compensation_toggle`, `v_ifcs_proximity_assist_off`, `v_ifcs_proximity_assist_on`, `v_ifcs_proximity_assist_toggle`, `v_ifcs_reset_gmeter_max`, `v_ifcs_speed_limiter_off`, `v_ifcs_speed_limiter_on`, `v_ifcs_speed_limiter_toggle`, `v_ifcs_speed_limiter_down` (holdable), `v_ifcs_speed_limiter_up` (holdable), `v_ifcs_stability_off`, `v_ifcs_stability_on`, `v_ifcs_stability_toggle`, `v_ifcs_toggle_esp`, `v_ifcs_vector_decoupling_off`, `v_ifcs_vector_decoupling_on`, `v_ifcs_vector_decoupling_toggle`, `v_ifcs_wind_compensation_off`, `v_ifcs_wind_compensation_on`, `v_ifcs_wind_compensation_toggle`, `v_ifcs_throttle_swap_mode`, `v_ifcs_throttle_set_sticky`, `v_ifcs_throttle_set_normal`, `v_master_mode_cycle`, `v_master_mode_set_nav`, `v_master_mode_set_scm`, `v_transform_cycle`, `v_transform_deploy`, `v_transform_retract`, `v_vtol_off`, `v_vtol_on`, `v_vtol_toggle` |
| `player_emotes` | 34 | `emote_agree`, `emote_angry`, `emote_atease`, `emote_attention`, `emote_blah`, `emote_bored`, `emote_bow`, `emote_burp`, `emote_cheer`, `emote_chicken`, `emote_clap`, `emote_come`, `emote_cry`, `emote_dance`, `emote_disagree`, `emote_failure`, `emote_flex`, `emote_flirt`, `emote_gasp`, `emote_gloat`, `emote_greet`, `emote_laugh`, `emote_launch`, `emote_point`, `emote_rude`, `emote_salute`, `emote_sit`, `emote_sleep`, `emote_smell`, `emote_taunt`, `emote_threaten`, `emote_wait`, `emote_wave`, `emote_whistle` |
| `seat_general` | 26 | `v_close_all_doors`, `v_lock_all_doors`, `v_lock_all_ports`, `v_open_all_doors`, `v_toggle_all_doorlocks`, `v_toggle_all_doors`, `v_toggle_all_portlocks`, `v_unlock_all_doors`, `v_unlock_all_ports`, `v_eject`, `v_emergency_exit`, `v_enter_remote_turret_1`, `v_enter_remote_turret_2`, `v_enter_remote_turret_3`, `v_light_amplification_off`, `v_light_amplification_on`, `v_light_amplification_toggle`, `v_operator_mode_cycle_back`, `v_operator_mode_cycle_forward`, `v_set_flight_mode`, `v_set_guns_mode`, `v_set_mining_mode`, `v_set_quantum_mode`, `v_set_refuel_mode`, `v_set_salvage_mode`, `v_set_scan_mode` |
| `spaceship_weapons` | 21 | `v_weapon_gimbals_state_set_locked`, `v_weapon_gimbals_state_set_unlocked`, `v_weapon_gimbals_state_toggle`, `v_weapon_pip_combination_type_set_combined_weapon_group`, `v_weapon_pip_combination_type_set_single`, `v_weapon_pip_combination_type_toggle`, `v_weapon_pip_fade_off`, `v_weapon_pip_fade_on`, `v_weapon_pip_fade_toggle`, `v_weapon_pip_prec_line_off`, `v_weapon_pip_prec_line_on`, `v_weapon_pip_prec_line_toggle`, `v_weapon_pip_set_lag`, `v_weapon_pip_set_lead`, `v_weapon_pip_toggle_lead_lag`, `v_weapon_staggered_fire_off`, `v_weapon_staggered_fire_on`, `v_weapon_staggered_fire_toggle`, `v_weapon_ui_scale_off`, `v_weapon_ui_scale_on`, `v_weapon_ui_scale_toggle` |
| `spaceship_salvage` | 16 | `v_salvage_toggle_gimbal_mode`, `v_salvage_reset_gimbal`, `v_salvage_increase_beam_spacing`, `v_salvage_decrease_beam_spacing`, `v_salvage_toggle_beam_spacing_axis`, `v_salvage_focus_all_heads`, `v_salvage_focus_left`, `v_salvage_focus_right`, `v_salvage_focus_fracture`, `v_salvage_focus_disintegrate`, `v_salvage_cycle_modifiers_focused`, `v_salvage_cycle_modifiers_left`, `v_salvage_cycle_modifiers_right`, `v_salvage_cycle_modifiers_structural`, `tractor_beam_vehicle_increase_distance`, `tractor_beam_vehicle_decrease_distance` |
| `spaceship_power` | 12 | `v_power_set_off`, `v_power_set_on`, `v_power_set_shields_off`, `v_power_set_shields_on`, `v_power_set_thrusters_off`, `v_power_set_thrusters_on`, `v_power_set_weapons_off`, `v_power_set_weapons_on`, `v_power_toggle`, `v_power_toggle_shields`, `v_power_toggle_thrusters`, `v_power_toggle_weapons` |
| `player_input_optical_tracking` | 7 | `foip_cyclechannel`, `foip_viewownplayer` (holdable), `headtrack_enabled`, `headtrack_recenter_device`, `hmd_recenter`, `hmd_theater_mode_toggle`, `hmd_toggle` |
| `spaceship_mining` | 6 | `v_toggle_mining_laser_type`, `v_mining_use_consumable1`, `v_mining_use_consumable2`, `v_mining_use_consumable3`, `v_mining_use_permanent_modifier`, `v_jettison_volatile_cargo` |
| `player` | 5 | `mobiglas`, `toggleEquipHelmet`, `toggle_flashlight`, `v_starmap`, `visor_wipe` |
| `lights_controller` | 3 | `v_lights`, `v_lights_off`, `v_lights_on` |
| `spaceship_scanning` | 3 | `v_scanning_trigger_scan` (holdable), `v_inc_scan_focus_level`, `v_dec_scan_focus_level` |
| `spaceship_general` | 2 | `v_flightready`, `v_self_destruct` |
| `player_choice` | 1 | `pc_pit_inventory` |
| `spaceship_docking` | 1 | `v_toggle_docking_request` |
| `spaceship_quantum` | 1 | `v_toggle_qdrive_engagement` |
| `spaceship_radar` | 1 | `v_invoke_ping` (holdable) |
| `spaceship_target_hailing` | 1 | `v_target_hail` |

The full list with categories is in `actions.json`. Ship actions likely return `MAP_INACTIVE` when not seated in a ship; this was not tested.

**Take care with:** `v_self_destruct`, `v_eject` and `v_emergency_exit`. Any program on the PC can send these while the API is enabled.

## Tooling built

Two working clients exist: a command-line client for all three methods and a live web dashboard. Both are Node.js with no packages to install.

&#91;embedded content: tooling architecture: game, CLI client, dashboard bridge, browser\]

Browsers cannot speak gRPC directly, so the dashboard uses a small bridge. It keeps one `TelemetryStream` open and forwards each frame to the page as Server-Sent Events (SSE).

| File | Purpose |
| --- | --- |
| `proto/api.proto`, `proto/types.proto` | Recovered schema (appendix); usable with any gRPC toolkit |
| `proto/*.desc` | The raw descriptors exactly as extracted from the executable |
| `tools/desc.js` | Protobuf decoding, descriptor-to-`.proto` conversion and extraction from `StarCitizen.exe` |
| `tools/schema.js` | Loads the descriptors and decodes any message into JSON |
| `tools/live.js` | CLI: `list`, `stream [seconds]`, `trigger <action> [hold_ms]` |
| `tools/dashboard.js` | Bridge: gRPC stream in, SSE out, serves the page on `http://localhost:8088` |
| `tools/dashboard.html` | Dashboard: character, environment, ship, flight, systems and warning lights, flight assist, weapons, force feedback, event log |
| `tools/findstr.js` | Searches a large binary for a string and prints the readable text around each hit |

The dashboard dims the ship panels when no ship data arrives, and shows "waiting for game" until the API is reachable.

## Caveats and open questions

The API was found in a test build before Cloud Imperium documented it; expect it to change between patches.

- **Build:** everything was found on PTU build 13248297 on 22 Nov 2026. Names, fields and the port may change before or after release to LIVE.
- **Terms:** tools that connect to the game fall under the [Star Citizen Developer Terms](https://github.com/cig-oss/starcitizen-sdk/blob/main/LICENSE): free of charge, every action started by the player, telemetry kept on the player's PC, no game artwork.
- **Ship data not yet seen:** only the actor frame has been observed live (on foot). Vehicle, weapons, events, force-feedback and turret frames are known from the schema but not yet confirmed with real data.
- **Units** (from the SDK): speed in m/s, altitude in metres, temperature in °C, atmospheric density in kg/m³; fuel, hull and shields run from 0 to 1.
- **Action limits** (from the SDK): `RATE_LIMITED` when the same action is sent again within 200 ms or a hold of it is still active; `FILTERED` when the game blocks the action, for example in a cutscene or with a menu open. With actions off, the call fails with `PERMISSION_DENIED`.
- **Security:** while enabled, any program on the PC that has the passphrase can read the character's state and trigger actions, including self-destruct.

### Open questions

- [ ] Confirm vehicle, weapons and event frames with real data while flying
- [x] Confirm units for speed, altitude, fuel, hull health and shields
- [x] Measure the rate limit for `TriggerGameAction`
- [ ] Check whether the stream rate changes in a ship (about 19 per second on foot)
- [x] Check whether the API appears on LIVE builds (yes, 5.0.205)
- [ ] See quantum travel and tracked-contract data live

## Appendix: recovered .proto files

Both files were decoded from the descriptors built into `StarCitizen.exe` (PTU 5.0.205, build 13461600). Every live response decoded cleanly against them. They work with any gRPC toolkit, for example `protoc` or `grpcurl -proto`.

### api.proto

```proto
// file: sc/game/telemetry/v1/api.proto
syntax = "proto3";
package sc.game.telemetry.v1;
import "sc/game/telemetry/v1/types.proto";

service GameTelemetryService {
  rpc TelemetryStream (.sc.game.telemetry.v1.TelemetryStreamRequest) returns (stream .sc.game.telemetry.v1.TelemetryStreamResponse);
  rpc TriggerGameAction (.sc.game.telemetry.v1.TriggerGameActionRequest) returns (.sc.game.telemetry.v1.TriggerGameActionResponse);
  rpc ListTriggerableActions (.sc.game.telemetry.v1.ListTriggerableActionsRequest) returns (.sc.game.telemetry.v1.ListTriggerableActionsResponse);
}

enum TriggerGameActionStatus {
  TRIGGER_GAME_ACTION_STATUS_UNSPECIFIED = 0;
  TRIGGER_GAME_ACTION_STATUS_OK = 1;
  TRIGGER_GAME_ACTION_STATUS_UNKNOWN_ACTION = 2;
  TRIGGER_GAME_ACTION_STATUS_MAP_INACTIVE = 3;
  TRIGGER_GAME_ACTION_STATUS_RATE_LIMITED = 4;
  TRIGGER_GAME_ACTION_STATUS_FAILED = 5;
  TRIGGER_GAME_ACTION_STATUS_HOLD_NOT_ALLOWED = 6;
  TRIGGER_GAME_ACTION_STATUS_FILTERED = 7;
}

message TelemetryStreamRequest {
}

message TelemetryStreamResponse {
  .sc.game.telemetry.v1.FrameHeader header = 1;
  .sc.game.telemetry.v1.VehicleFrame vehicle = 3;
  .sc.game.telemetry.v1.WeaponsFrame weapons = 4;
  .sc.game.telemetry.v1.EventsFrame events = 5;
  .sc.game.telemetry.v1.ActorFrame actor = 6;
  .sc.game.telemetry.v1.ForceFeedbackFrame force_feedback = 7;
  .sc.game.telemetry.v1.TurretFrame turret = 8;
  .sc.game.telemetry.v1.GameFrame game = 9;
}

message TriggerGameActionRequest {
  string action_name = 1;
  optional uint32 hold_ms = 2;
}

message TriggerGameActionResponse {
  .sc.game.telemetry.v1.TriggerGameActionStatus status = 1;
  string message = 2;
}

message ListTriggerableActionsRequest {
}

message TriggerableAction {
  string action_name = 1;
  string category = 2;
  bool holdable = 3;
}

message ListTriggerableActionsResponse {
  repeated .sc.game.telemetry.v1.TriggerableAction actions = 1;
}
```

### types.proto

```proto
// file: sc/game/telemetry/v1/types.proto
syntax = "proto3";
package sc.game.telemetry.v1;

enum VehicleComponentDeploymentState {
  VEHICLE_COMPONENT_DEPLOYMENT_STATE_UNSPECIFIED = 0;
  VEHICLE_COMPONENT_DEPLOYMENT_STATE_RETRACTED = 1;
  VEHICLE_COMPONENT_DEPLOYMENT_STATE_DEPLOYING = 2;
  VEHICLE_COMPONENT_DEPLOYMENT_STATE_DEPLOYED = 3;
  VEHICLE_COMPONENT_DEPLOYMENT_STATE_RETRACTING = 4;
}

enum VehicleType {
  VEHICLE_TYPE_UNSPECIFIED = 0;
  VEHICLE_TYPE_SPACESHIP = 1;
  VEHICLE_TYPE_GROUND = 2;
  VEHICLE_TYPE_GRAVLEV = 3;
  VEHICLE_TYPE_BOAT = 4;
}

enum VehicleMasterMode {
  VEHICLE_MASTER_MODE_UNSPECIFIED = 0;
  VEHICLE_MASTER_MODE_NAVIGATION = 1;
  VEHICLE_MASTER_MODE_SCM = 2;
  VEHICLE_MASTER_MODE_STEALTH = 3;
}

enum ActorLocomotionState {
  ACTOR_LOCOMOTION_STATE_UNSPECIFIED = 0;
  ACTOR_LOCOMOTION_STATE_ON_FOOT = 1;
  ACTOR_LOCOMOTION_STATE_EVA = 2;
  ACTOR_LOCOMOTION_STATE_SEATED = 3;
}

enum ActorCrewRole {
  ACTOR_CREW_ROLE_UNSPECIFIED = 0;
  ACTOR_CREW_ROLE_PILOT = 1;
  ACTOR_CREW_ROLE_GUNNER = 2;
  ACTOR_CREW_ROLE_CREW = 3;
}

enum ActorOperatorMode {
  ACTOR_OPERATOR_MODE_UNSPECIFIED = 0;
  ACTOR_OPERATOR_MODE_INACTIVE = 1;
  ACTOR_OPERATOR_MODE_FLIGHT = 2;
  ACTOR_OPERATOR_MODE_COMBAT = 3;
  ACTOR_OPERATOR_MODE_TURRET = 4;
  ACTOR_OPERATOR_MODE_MISSILE = 5;
  ACTOR_OPERATOR_MODE_SCANNING = 6;
  ACTOR_OPERATOR_MODE_MINING = 7;
  ACTOR_OPERATOR_MODE_QUANTUM_NAVIGATION = 8;
  ACTOR_OPERATOR_MODE_REFUEL = 9;
  ACTOR_OPERATOR_MODE_SALVAGE = 11;
}

enum QuantumTravelState {
  QUANTUM_TRAVEL_STATE_UNSPECIFIED = 0;
  QUANTUM_TRAVEL_STATE_OFF = 1;
  QUANTUM_TRAVEL_STATE_IDLE = 2;
  QUANTUM_TRAVEL_STATE_ALIGNING = 3;
  QUANTUM_TRAVEL_STATE_TRAVELING = 4;
  QUANTUM_TRAVEL_STATE_COOLDOWN = 5;
}

enum GameState {
  GAME_STATE_UNSPECIFIED = 0;
  GAME_STATE_FRONT_END = 1;
  GAME_STATE_LOADING = 2;
  GAME_STATE_IN_GAME = 3;
}

message Availability {
  bool enabled = 1;
  bool active = 2;
}

message Gauge {
  float current = 1;
  float max = 2;
}

message VehicleDoorState {
  enum DoorOpenState {
    DOOR_OPEN_STATE_UNSPECIFIED = 0;
    DOOR_OPEN_STATE_OPENED = 1;
    DOOR_OPEN_STATE_CLOSED = 2;
  }
  enum DoorLockState {
    DOOR_LOCK_STATE_UNSPECIFIED = 0;
    DOOR_LOCK_STATE_UNLOCKED = 1;
    DOOR_LOCK_STATE_LOCKED = 2;
  }
  .sc.game.telemetry.v1.VehicleDoorState.DoorOpenState open_state = 1;
  .sc.game.telemetry.v1.VehicleDoorState.DoorLockState lock_state = 2;
}

message VehicleFlightSettings {
  .sc.game.telemetry.v1.Availability ifcs_coupled = 1;
  .sc.game.telemetry.v1.Availability ifcs_esp = 2;
  .sc.game.telemetry.v1.Availability ifcs_gravity_compensation = 3;
  .sc.game.telemetry.v1.Availability ifcs_g_safe = 4;
  .sc.game.telemetry.v1.Availability ifcs_cruise_mode = 5;
  bool ifcs_spacebreak_enables_boost = 6;
  .sc.game.telemetry.v1.Availability ifcs_speed_limiter = 7;
  .sc.game.telemetry.v1.Availability ifcs_proximity_assist = 8;
  .sc.game.telemetry.v1.Availability ifcs_proximity_assist_landing = 9;
  .sc.game.telemetry.v1.Availability ifcs_stability = 10;
  .sc.game.telemetry.v1.Availability ifcs_core = 11;
  bool advanced_hud_enabled_scm = 12;
  bool advanced_hud_enabled_nav = 13;
  bool advanced_hud_labels = 14;
  bool course_prediction = 15;
  .sc.game.telemetry.v1.Availability ifcs_wind_compensation = 16;
  bool ifcs_g_safe_disabled_by_boost = 17;
  .sc.game.telemetry.v1.Availability ifcs_command_behaviour = 18;
  bool flight_light_amplification = 19;
}

message VehicleFlightState {
  bool is_landed = 1;
  optional .sc.game.telemetry.v1.VehicleComponentDeploymentState gear = 2;
  optional .sc.game.telemetry.v1.VehicleComponentDeploymentState vtol = 3;
  optional .sc.game.telemetry.v1.VehicleComponentDeploymentState transformation = 4;
}

message VehicleFlight {
  .sc.game.telemetry.v1.VehicleFlightState state = 1;
  .sc.game.telemetry.v1.VehicleFlightSettings settings = 2;
  .sc.game.telemetry.v1.VehicleFlightInstruments instruments = 3;
}

message VehicleFlightInstruments {
  float speed = 1;
  float hydrogen_fuel = 2;
  optional float quantum_fuel = 3;
  optional .sc.game.telemetry.v1.Gauge g_meter = 4;
  .sc.game.telemetry.v1.VehicleThrusterBoost boost = 5;
  optional float altitude = 6;
  float radar_altitude = 7;
  float vertical_speed_indicator = 8;
  float atmospheric_density = 9;
  float heading = 10;
}

message VehicleThrusterBoost {
  bool engaged = 1;
  float output = 2;
  float reserves = 3;
  bool critical = 4;
}

message VehiclePowerState {
  bool powerplants = 1;
  bool engines = 2;
  bool weapons = 3;
  bool coolers = 4;
  bool life_support = 5;
  bool gravity_generators = 6;
  bool sensors = 7;
  bool shield_generators = 8;
  bool shield_emitters = 9;
}

message VehicleAnnunciator {
  enum AnnunciatorState {
    ANNUNCIATOR_STATE_UNSPECIFIED = 0;
    ANNUNCIATOR_STATE_NOMINAL = 1;
    ANNUNCIATOR_STATE_OFF = 2;
    ANNUNCIATOR_STATE_MINOR_FLASHING = 3;
    ANNUNCIATOR_STATE_MINOR_ON = 4;
    ANNUNCIATOR_STATE_MAJOR_FLASHING = 5;
    ANNUNCIATOR_STATE_MAJOR_ON = 6;
  }
  .sc.game.telemetry.v1.VehicleAnnunciator.AnnunciatorState pwr = 1;
  .sc.game.telemetry.v1.VehicleAnnunciator.AnnunciatorState wpn = 2;
  .sc.game.telemetry.v1.VehicleAnnunciator.AnnunciatorState thr = 3;
  .sc.game.telemetry.v1.VehicleAnnunciator.AnnunciatorState shld = 4;
  .sc.game.telemetry.v1.VehicleAnnunciator.AnnunciatorState cool = 5;
  .sc.game.telemetry.v1.VehicleAnnunciator.AnnunciatorState qdrv = 6;
  .sc.game.telemetry.v1.VehicleAnnunciator.AnnunciatorState radr = 7;
  .sc.game.telemetry.v1.VehicleAnnunciator.AnnunciatorState prox = 8;
  .sc.game.telemetry.v1.VehicleAnnunciator.AnnunciatorState hit = 9;
  .sc.game.telemetry.v1.VehicleAnnunciator.AnnunciatorState misl = 10;
}

message VehicleShields {
  float level = 1;
  repeated float faces = 2;
}

message VehicleMasterModeState {
  .sc.game.telemetry.v1.VehicleMasterMode mode = 1;
  bool spooled = 2;
}

message VehicleState {
  string name = 1;
  string class_name = 2;
  string manufacturer = 3;
  .sc.game.telemetry.v1.VehicleType type = 4;
  bool lights_enabled = 5;
  optional .sc.game.telemetry.v1.VehicleDoorState doors = 6;
  optional .sc.game.telemetry.v1.VehicleAnnunciator annunciators = 7;
  optional .sc.game.telemetry.v1.VehicleFlight flight = 8;
  optional .sc.game.telemetry.v1.VehiclePowerState power = 9;
  optional .sc.game.telemetry.v1.VehicleShields shields = 10;
  optional float health = 11;
  optional .sc.game.telemetry.v1.VehicleMasterModeState master_mode = 12;
  optional .sc.game.telemetry.v1.VehicleQuantumTravel quantum_travel = 13;
}

message VehicleFrame {
  .sc.game.telemetry.v1.VehicleState state = 2;
}

message WeaponsSettings {
  bool fallback_convergence_distance = 1;
  bool magnified_ui = 2;
  bool precision_lines = 3;
  bool staggered_fire = 4;
  bool use_lag_pips = 5;
  bool use_single_pips = 6;
  bool use_fading_pips = 7;
  bool gimbals_locked = 8;
}

message WeaponState {
  string name = 1;
  bool is_powered = 2;
  bool ready_to_fire = 3;
  bool contained_in_preset = 4;
}

message Countermeasures {
  enum CountermeasureType {
    COUNTERMEASURE_TYPE_UNSPECIFIED = 0;
    COUNTERMEASURE_TYPE_DECOY = 1;
    COUNTERMEASURE_TYPE_NOISE = 2;
  }
  .sc.game.telemetry.v1.Countermeasures.CountermeasureType type = 1;
  uint32 amount = 2;
}

message WeaponsFrame {
  .sc.game.telemetry.v1.WeaponsSettings settings = 1;
  uint32 preset_index = 2;
  string preset_name = 3;
  repeated .sc.game.telemetry.v1.WeaponState weapons = 4;
  repeated .sc.game.telemetry.v1.Countermeasures countermeasures = 5;
}

message GameEvent {
  enum GameEventType {
    GAME_EVENT_TYPE_UNSPECIFIED = 0;
    GAME_EVENT_TYPE_ACTOR_SPAWN = 1;
    GAME_EVENT_TYPE_ACTOR_DEAD = 2;
    GAME_EVENT_TYPE_ACTOR_ENTER_SEAT = 3;
    GAME_EVENT_TYPE_ACTOR_LEAVE_SEAT = 4;
    GAME_EVENT_TYPE_ACTOR_RESPAWN = 5;
    GAME_EVENT_TYPE_ACTOR_DOWNED = 6;
  }
  .sc.game.telemetry.v1.GameEvent.GameEventType type = 1;
}

message EventsFrame {
  repeated .sc.game.telemetry.v1.GameEvent events = 1;
}

message AxisFeedback {
  float resistance = 1;
  float damping = 2;
}

message FeedbackAxes {
  .sc.game.telemetry.v1.AxisFeedback x = 1;
  .sc.game.telemetry.v1.AxisFeedback y = 2;
  .sc.game.telemetry.v1.AxisFeedback z = 3;
}

message ForceFeedbackFrame {
  .sc.game.telemetry.v1.FeedbackAxes angular = 2;
  .sc.game.telemetry.v1.FeedbackAxes linear = 3;
  float gunfire = 4;
  float stick_shaker = 5;
}

message LocationName {
  string id = 1;
  string display_name = 2;
}

message ActorLocation {
  repeated .sc.game.telemetry.v1.LocationName hierarchy = 1;
  optional .sc.game.telemetry.v1.LocationName jurisdiction = 2;
  bool armistice_zone = 3;
}

message VehicleQuantumTravel {
  .sc.game.telemetry.v1.QuantumTravelState state = 1;
  float spool_ratio = 2;
  float calibration_ratio = 3;
  optional .sc.game.telemetry.v1.LocationName destination = 4;
  optional float eta_seconds = 5;
  optional double remaining_distance_m = 6;
}

message ActorVitals {
  .sc.game.telemetry.v1.Gauge health = 1;
  .sc.game.telemetry.v1.Gauge oxygen = 2;
  .sc.game.telemetry.v1.Gauge hunger = 3;
  .sc.game.telemetry.v1.Gauge thirst = 4;
  .sc.game.telemetry.v1.Gauge body_temperature = 5;
  float heart_rate = 7;
  float gravity = 8;
  float pressure = 9;
  int32 intoxication_level = 10;
}

message ActorEnvironment {
  float external_temperature = 1;
  float ambient_radiation_rate = 2;
  bool breathable_atmosphere = 3;
}

message ContractObjective {
  string text = 1;
}

message ContractDetails {
  string contract_id = 1;
  string title = 2;
  string giver_name = 3;
  optional .sc.game.telemetry.v1.ContractObjective current_objective = 4;
  uint32 objectives_completed = 5;
  uint32 objectives_total = 6;
  optional int64 ends_at_unix_ms = 7;
}

message ActorContract {
  uint32 revision = 1;
  optional .sc.game.telemetry.v1.ContractDetails details = 2;
}

message ActorState {
  .sc.game.telemetry.v1.ActorLocomotionState locomotion = 1;
  .sc.game.telemetry.v1.ActorCrewRole crew_role = 2;
  string seat_name = 3;
  int64 uec_balance = 4;
  optional .sc.game.telemetry.v1.ActorOperatorMode operator_mode = 5;
  optional .sc.game.telemetry.v1.ActorLocation location = 6;
  optional .sc.game.telemetry.v1.ActorContract tracked_contract = 7;
  uint32 crime_stat = 8;
  string player_name = 9;
}

message ActorFrame {
  .sc.game.telemetry.v1.ActorVitals vitals = 1;
  .sc.game.telemetry.v1.ActorState state = 2;
  .sc.game.telemetry.v1.ActorEnvironment environment = 3;
}

message TurretFrame {
  bool light_amplification = 1;
}

message FrameHeader {
  uint64 sequence = 1;
  int64 game_time_unix_ms = 2;
}

message VideoMemory {
  uint32 used_mb = 1;
  uint32 budget_mb = 2;
}

message NetworkStats {
  float ping_ms = 1;
  float packet_loss_percent = 2;
  uint32 bits_per_second_in = 3;
  uint32 bits_per_second_out = 4;
}

message ServerPerformance {
  float fps = 1;
  float min_frame_time_ms = 2;
  float max_frame_time_ms = 3;
  uint32 hitch_count = 4;
}

message GameDebugInfo {
  float fps = 1;
  float frame_time_ms = 2;
  float main_thread_ms = 3;
  float render_thread_ms = 4;
  optional float gpu_ms = 5;
  optional .sc.game.telemetry.v1.VideoMemory vram = 6;
  optional .sc.game.telemetry.v1.NetworkStats network = 7;
  optional .sc.game.telemetry.v1.ServerPerformance server = 8;
  int64 universe_time_unix_ms = 9;
  optional string shard_id = 10;
  optional string shard_name = 11;
}

message GameFrame {
  .sc.game.telemetry.v1.GameState state = 1;
  bool menu_open = 2;
  string game_mode = 3;
  optional .sc.game.telemetry.v1.GameDebugInfo debug = 5;
}
```
