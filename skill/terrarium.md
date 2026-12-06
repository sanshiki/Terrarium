---
name: terrarium
description: Build a tModLoader mod, run it in a real game with a scripted JSON scenario, and read back screenshots, a GIF, logs and assertion results. Use it after changing gameplay or visual code in a tML mod, or when the user asks to test, run, screenshot or verify a mod in game.
---

# Terrarium test loop

Terrarium builds your mod with tML, starts the game with an isolated test character and world, plays a JSON scenario (give an item, hold use, wait, capture, assert) and writes the results to disk. You read the results and keep editing. No one has to click Build + Reload or enter a world.

## First-time setup

Check whether Terrarium is installed: `scripts/run.py` exists in the folder named `TerrariumCore`. If it is not there, install it:

```
git clone <repository URL> TerrariumCore
python TerrariumCore/scripts/setup.py
```

`setup.py` finds tML, prepares the isolated save with the bundled test character and world, builds Terrarium and plays the `Smoke` scenario. A game window opens for about half a minute: do not touch it. It must print `Terrarium is ready` and exit with code 0. If it fails, the message says what is missing (Python version, folder name, tML not found, build error). Set `TERRARIUM_TML_DIR` when tML is not found. Do not edit the files in `assets/`.

## Run

From the Terrarium repo (the folder cloned to `tModLoader/ModSources/TerrariumCore`):

```
python scripts/run.py --mod-src <path to the mod under test> <scenario>
```

- `<scenario>` is a file name without `.json`. It is looked up in `<mod-src>/TerrariumTests/` first, then in Terrarium's own `scenarios/`. A path to a json file also works.
- `--no-mod` tests Terrarium alone (for example `Smoke`).
- `--timeout <seconds>` kills the game when it hangs. Default 180.
- `--skip-build` reuses the `.tmod` files from the last build.
- History is automatically pruned before and after each run: at most 20 runs, 2 GiB,
  and 7 days. `--keep-runs`, `--max-run-gib`, and `--max-run-days` override these limits
  (0 disables that limit); `--no-cleanup` disables pruning for this invocation.
  The newest/latest/current run, `.keep`-marked runs, unfinished runs updated within
  24 hours, and trees containing links are protected and may exceed the limits.
  Copy important results elsewhere or create a `.keep` file inside the run directory.
  `python scripts/cleanup.py` previews cleanup; add `--apply` to delete old results.
  Cleanup only manages timestamp directories in `runs/`, respecting `TERRARIUM_HOME`.

If the mod under test lists `modReferences` or `weakReferences` in `build.txt`, `run.py` copies those mods into the isolated save from the Workshop folder or the player's `Mods` folder. A dependency that cannot be found is named in `summary.md`; ask the user to install it or set `TERRARIUM_MODS_DIRS`.

A run takes roughly 20 to 60 seconds. It opens a 1280x720 game window and closes it by itself. Do not close or click the window while it runs.

Setup and each run merge automation settings into the isolated `config.json`. tML welcome/update notices are marked as seen for the installed build, and new/updated/removed mod notifications are disabled. Other mods' custom startup dialogs may need separate configuration.

Do not use `dotnet build` to validate. The run builds through tML's own `-build`, which is the authority for this project.

## Read the result

Everything is in `.terrarium/runs/latest/` (a link to the newest `.terrarium/runs/<timestamp>/`). Read in this order:

1. The exit code and `summary.md`: status and one line per assertion.
2. `contact_sheet.png`: up to 12 evenly spaced frames, each labelled `fNNNN`. Look at it before claiming a visual change works.
3. `frames/NNNN.png` for the full-size frame matching that label. `anim.gif` is the same frames as an animation.
4. `build.log`, `client.log`, `result.json` when something failed.

| Exit code | Status | Meaning and where to look |
|---|---|---|
| 0 | passed | all assertions passed, no errors |
| 1 | failed | an assertion failed or the scenario threw. `summary.md`, `result.json`, `client.log` |
| 3 | build-failed | compile error with file and line in `build.log`. The game was not started |
| 4 | timeout | the game was killed. `client.log`, `stdout.log` |
| 5 | no-result | the game exited without writing `result.json`, usually a crash. `client.log` |

Passing assertions do not prove the picture is right. An assertion that a projectile exists says nothing about whether it is drawn. Check the frames.

Use `result.json.captures` to map a PNG to the action it shows. Each saved image has an entry such as `{ "index": 35, "gameFrame": 170, "activeStep": 4, "stepDo": "use", "stepElapsed": 14 }`. `index` matches `frames/0035.png` and the sheet label `f0035`; it stays continuous across multiple `capture` steps. `gameFrame` counts game updates since entering the world, including warmup (the same counter as top-level `frames`). `activeStep` is the zero-based index in the scenario's `steps` array and `stepDo` is its verb. `stepElapsed` counts game updates since that step began, starting at `0`. Values are sampled when saving the drawn frame. When all steps have ended but recording continues, `activeStep`, `stepDo` and `stepElapsed` are `null`. Use these records to identify phases rather than calculating them from `every` and `count`.

## Write a scenario

Put scenarios of the mod under test in `<mod-src>/TerrariumTests/<Name>.json`. Do not add test code to the mod itself. Content is addressed by name at runtime: `"ModName/ItemName"`, or a vanilla name such as `"CopperPickaxe"`.

```json
{
  "name": "MyScenario",
  "steps": [
    { "do": "clear_npcs" },
    { "do": "give", "item": "MyMod/MyWeapon" },
    { "do": "select", "item": "MyMod/MyWeapon" },
    { "do": "capture", "every": 3, "count": 40, "crop": [640, 360] },
    { "do": "use", "frames": 90, "aim": [160, 0], "release": false },
    { "do": "assert", "name": "projectile exists", "check": "projectile_count", "type": "MyMod/MyProj", "min": 1 },
    { "do": "wait", "frames": 40 }
  ]
}
```

Steps run one after another. A step that takes time (`use`, `wait`) holds up the next one until it is done. The first step starts about 60 frames after the world is entered.

| Verb | Arguments | Effect |
|---|---|---|
| `teleport` | `x`, `y` (tiles, feet position) | move the player |
| `clear_npcs` | `town` (default false) | remove non-town NPCs |
| `give` | `item`, `stack` (1), `slot` (first free hotbar slot) | put an item on the hotbar |
| `select` | `item` | select the first hotbar slot holding it |
| `use` | `frames` (30), `button` ("left"), `aim` ([160,0]), `follow`, `aim_world`, `release` (true) | hold a mouse button |
| `spawn_projectile` | `type`, `offset` ([0,-48]), `velocity`, `damage`, `knockback`, `ai` | spawn a projectile near the player |
| `wait` | `frames` (30) | do nothing |
| `capture` | `every` (1), `count` (1), `crop` ([w,h], optional) | start recording, then continue immediately |
| `assert` | `name`, `check`, see below | record pass or fail, the run continues |

Details that matter:

- `aim` is the cursor offset from the player centre in pixels, fixed when the step starts. Use `"follow": true` to keep it relative to the moving player, or `aim_world` ([x, y] in tiles) for an absolute point.
- `"button": "right"` holds the right mouse button (alt use) instead of the left one. Items that react to `Player.controlUseTile`, or to `altFunctionUse`, need this.
- `"release": false` keeps the button down after the step, so a following `assert` sees the item mid-hold. Input is released when the run ends.
- `capture` does not wait. Put `use` and `wait` steps after it so the frames cover the action. The run ends when all steps are done and the recorder has written its last frame. `crop` centres on the player and ignores zoom.
- `assert` checks: `projectile_count` (`type`, `min`, `max`), `npc_count` (`min`, `max`), `player_alive`, `item_selected` (`item`), `tile_active` (`offset` in pixels from the player now, or the last `use` aim target when omitted; `active` true by default).
- The test character is kept at full life and mana, and the world is held at midday with no rain. Before each run the pristine test character and world are restored from `assets/`, so every run starts from the same state, even after digging or chopping.

## Every run is a cold start

Each run launches a fresh game and plays the scenario about a second after the world loads. A normal player has usually used an item, or had its assets loaded, long before. That difference exposes bugs a human rarely sees, and it can also make a scenario look broken when the mod is fine.

- **First use is the first use.** Anything loaded lazily on first use is still unloaded when the scenario's first step runs. A known case: `ModContent.Request<Texture2D>(path).Value` is asynchronous by default, so the first read returns a 1x1 placeholder. If an effect keeps that texture for its whole life, the first use draws nothing and later uses are fine. In a real game this showed up only when the first thing used after entering the world was the right-click raise, not the left-click swing. The fix is `AssetRequestMode.ImmediateLoad`, or reading `.Value` at draw time.
- **A missing visual on the first use is a lead, not a verdict.** Before blaming the rendering code, run the same scenario with a warm-up: use the item once, `wait`, then do the action under test. If the second use looks right and the first does not, suspect lazy loading. If both look wrong, the problem is in the drawing or the state logic.
- **To test the warmed-up state**, put a throwaway use of the item at the start of the scenario. To test what a new player sees, leave it out. Say in the scenario `name` or in your report which one you tested.
- **Look at the frames, not only the asserts.** A projectile can exist and pass `projectile_count` while its cloth, trail or glow is not drawn. When a visual is missing, log the draw inputs (texture size, quality gate, bounds) from the mod under test, run again, read `client.log`, then remove the log line.
- **Keep the crop large enough.** `crop` is centred on the player. A large projectile can extend 300 pixels above the player, so a 360-pixel-high crop cuts it off. Omit `crop` when you are not sure where the effect will be.

## Limits

- Single-player and local dedicated-server/client scenarios support process exit/rejoin, directional TCP stream delay/jitter, and checkpoint-gated transport closure. Real WAN conditions, IP packet loss/retransmission and the in-process reconnect UI are not simulated.
- Inputs include mouse buttons, aiming and horizontal movement. Register project-specific steps through a separate adapter rather than adding consumer branches to core.
- Do not run two runs at once. They share one save and one tML log.
- `tModLoader-Logs/client.log` in the tML install is rewritten on each launch. `run.py` copies it into the run folder, so read the copy.

## Test adapters and local multiplayer

Keep consumer-specific state decoding, private-field inspection and specialized GPU probes outside this repository. A consumer may declare separate test mods through `TerrariumTests/terrarium.json`; both runners discover and build them. Register namespaced steps and read-only probes through `TerrariumExtensions`, disposing registrations on unload. The production mod needs no Terrarium dependency.

`scripts/run_multiplayer.py --no-mod --observer --no-workshop MultiplayerSmoke` verifies local server/client operation independently. Consumer assertions run through external validator scripts; core records raw state and extension payloads. See [Docs/Extending.md](../Docs/Extending.md) for the full API, JSON report contract and runnable example adapter.

### Client process reconnect

Add `--reconnect-client-scenario SECOND` to the multiplayer runner to run a passing first scenario to completion, disconnect that client, wait `--reconnect-delay` seconds (default 2, 0..60), then rejoin with the same copied character and run SECOND. Keep a passive `--observer` for continuous remote observations; `--observer-scenario` is not supported with reconnect. Read both root and `reconnected-client/result.json`, `reconnect.json`, continuous server/observer traces and `verification.json`. A missing, invalid or failed second result cannot pass. Process exit/rejoin does not simulate packet loss or abrupt transport failure. Consumer-specific cleanup and gameplay assertions stay in the consumer adapter.

### Stream delay and forced disconnect

The multiplayer runner supports `--client-latency-ms BASE --client-jitter-ms JITTER --network-seed SEED` for a main-client-only TCP relay. BASE and JITTER are finite 0..1000 ms values, applied per direction to stream chunks with FIFO order preserved. Read `network.json` to confirm actual forwarded traffic, configured/scheduled delay, connection count and faults; do not describe this as IP packet loss or measured WAN latency.

For a transport fault, add `--disconnect-client-at-checkpoint NAME --reconnect-client-scenario SECOND`. FIRST must reach `{"do":"checkpoint","name":"NAME"}` after passing assertions, then wait. A checkpoint is explicitly incomplete, atomic, and separate from a full result. The runner closes the transport, stops only its owned client, then starts SECOND with the same isolated character. Read the checkpoint, `reconnected-client/result.json`, `reconnect.json`, continuous raw traces, `network.json` and `verification.json`. Missing/invalid/failed checkpoints or second results cannot pass. Use a passive observer; active observer scenarios remain incompatible with main-client reconnect.

### Observer process reconnect

Use `--observer --observer-scenario FIRST_VIEWER --reconnect-observer-scenario SECOND_VIEWER`. FIRST_VIEWER must pass and exit; Tester and the server stay online while a new Viewer process rejoins the same world with the copied character. Use barriers to keep Tester online through both phases. The default `--reconnect-delay` is 2 seconds (0..60). This cannot combine with main-client reconnect.

Inspect all three scenario results, `observer-reconnect.json`, `observer-test/` and `observer-reconnected/` captures, and `verification.json`. The server trace stays continuous. `observer-projectiles.jsonl` and `reconnected-observer-projectiles.jsonl` keep separate process clocks. Generic checks apply to the returned viewer; `--expect-unique` additionally requires the same identities across both observer phases. Missing observations fail. Consumer-specific state checks belong in external validators. The vanilla `ObserverReconnectSmoke` / `ObserverReconnectBefore` / `ObserverReconnectAfter` scenarios exercise this mode and test NPC health synchronization independently.
