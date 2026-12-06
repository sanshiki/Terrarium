![Terrarium](Docs/Branding/banner.png)

# Terrarium: Agent-in-the-Loop Framework for TModLoader Developers

Terrarium lets a coding agent (or you) test a tModLoader mod in the real game with one command. It builds the mod, starts tML with an isolated test character and world, plays a JSON scenario, then writes screenshots, an animated GIF, logs and assertion results to disk and closes the game. The agent reads the results and keeps editing. Nobody has to press Build + Reload or walk into a world by hand.

Basic scenarios need no test code or runtime dependency in the mod under test. Project-specific C# checks belong in separate test adapters, loaded through a consumer-owned manifest. Terrarium core stays independent of those projects.

```
python scripts/run.py --mod-src ../MyMod MyScenario
```

```
# Terrarium run: MyScenario
status: **passed**
- [x] projectile exists while held: count=1
frames: 40
```

## Requirements

- A desktop session on Windows with a tModLoader install (Steam). The tML dotnet bundled with it is used. Developed and tested against tML `1.4.4.9+2026.09.3.1`. The game opens a real window, so this does not work over SSH, in CI or in a container.
- Python 3.10 or newer. Pillow is installed by `setup.py` if it is missing.

There is no prebuilt `.tmod`. A `.tmod` is tied to one tML version, so Terrarium is built from source with your own tML.

## Install

Clone the repository, then run one command. The folder must be named `TerrariumCore`, the same as the mod name, because tML takes the mod name from the folder name. Anywhere works, including `tModLoader/ModSources`:

```
git clone https://github.com/sanshiki/Terrarium.git TerrariumCore
python TerrariumCore/scripts/setup.py
```

`setup.py` checks Python, installs Pillow if needed, finds your tML install (environment variable, then `ModSources/tModLoader.targets`, then your Steam libraries), prepares the isolated save with the test character **Tester** and world **Arena** from `assets/`, builds Terrarium and runs the `Smoke` scenario as a self-check. A game window opens for about half a minute. It prints `Terrarium is ready` and exits with code 0 when everything works, and it is safe to run again. Use `--skip-check` to skip starting the game and `--reset` to put Tester and Arena back to their pristine state.

The isolated save is separate from your normal one and holds only Terrarium, the mod under test and its dependencies, so your other mods and worlds are never touched.

Before each setup or run, Terrarium merges its window, audio and automation settings into the isolated `config.json`, preserving other keys. It reads the installed tML build version to mark welcome/update notices as seen and disables tML's new/updated/removed mod notifications, allowing unattended startup on a fresh save or after mod changes. Custom startup dialogs created by other mods may still need their own configuration.

If tML is not found, set `TERRARIUM_TML_DIR` to the folder that contains `tModLoader.dll`. Set `TERRARIUM_HOME` to keep the run state (`.terrarium/`) somewhere other than the repository folder.

For agents: copy `skill/terrarium.md` to `.claude/skills/terrarium/SKILL.md` in the project you are working on, or into your user-level skills folder.

### Let your agent install it

Give your coding agent this, with the link to this repository:

> Install Terrarium from <repository URL> so you can test my tModLoader mod in the real game. Clone it into a folder named `TerrariumCore`, run `python TerrariumCore/scripts/setup.py`, and tell me if it prints `Terrarium is ready`. If it fails, read the message and `.terrarium/runs/latest/summary.md`. Then copy `skill/terrarium.md` into this project's `.claude/skills/terrarium/SKILL.md`. The setup opens a game window for about half a minute, so do not touch it. Do not edit the files in `assets/`.

## Run

```
python scripts/run.py --mod-src <mod folder> <scenario>
python scripts/run.py --no-mod Smoke
```

| Option | Meaning |
|---|---|
| `--mod-src` | source folder of the mod under test. It is built and enabled together with Terrarium |
| `--no-mod` | enable Terrarium only |
| `--timeout` | seconds before a stuck game is killed (default 180) |
| `--skip-build` | reuse the `.tmod` files from the last build |
| `--test-mod-src` | additional independent test adapter source; repeatable; project manifests may declare these automatically |
| `--no-workshop` | enable only explicitly prepared local mods |
| `--draw-allocation-trace` | record the managed allocation delta across projectile drawing hooks |
| `--trace-types` | filter trace content by comma-separated names or qualified `Mod/Name` |
| `--keep-save` | do not put the pristine Tester and Arena back before the run |
| `--keep-runs` | maximum retained runs (default 20; 0 disables this limit) |
| `--max-run-gib` | maximum run history size in GiB (default 2; 0 disables this limit) |
| `--max-run-days` | maximum run age in days (default 7; 0 disables this limit) |
| `--no-cleanup` | disable automatic history cleanup for this invocation |

A scenario name is looked up in `<mod-src>/TerrariumTests/` and then in Terrarium's own `scenarios/`.

Exit codes: `0` passed, `1` failed assertion or scenario error, `3` build failed (the game is not started), `4` timeout, `5` the game exited without a result.

If the mod under test lists `modReferences` or `weakReferences` in its `build.txt`, `run.py` copies those mods into the isolated save from `TERRARIUM_MODS_DIRS` (a path list), the `Mods` folder next to `ModSources`, or the Steam Workshop folder, newest version first. A dependency that cannot be found is named in `summary.md`.

Results go to `.terrarium/runs/<timestamp>/`, and `.terrarium/runs/latest` points at the newest:

| File | Content |
|---|---|
| `summary.md` | status and one line per assertion |
| `result.json` | status, assertions, errors and per-frame step/timing metadata in `captures` |
| `frames/NNNN.png` | captured frames |
| `anim.gif` | the frames as an animation |
| `contact_sheet.png` | up to 12 evenly spaced frames, each labelled `fNNNN` to match `frames/NNNN.png` |
| `build.log` | tML build output, including compile errors with file and line |
| `client.log` | the game log of this run |

While a run is in progress, leave the game window alone. Runs share one save, so run them one at a time.

`run.py` cleans old timestamp directories in `runs/` before starting and after finishing,
oldest first when any retention limit is exceeded. This includes screenshots and GIFs as well
as logs. The newest run, `latest` target, current run, directories containing a `.keep` file,
unfinished runs modified within 24 hours, and trees containing links are protected. Protected
runs can exceed the limits; cleanup prints a notice in that case. Copy important results outside
`runs/`, or create an empty `.keep` file inside their run directory. Other state such as `save/`
and `multiplayer/` is outside this policy. `TERRARIUM_HOME` also applies to cleanup.

Preview existing history cleanup without launching the game, then apply the same policy:

```sh
python scripts/cleanup.py
python scripts/cleanup.py --apply
```

The cleanup command accepts `--keep-runs`, `--max-run-gib`, and `--max-run-days` too.

Each entry in `result.json.captures` describes one saved PNG, for example:

```json
{ "index": 35, "gameFrame": 170, "activeStep": 4, "stepDo": "use", "stepElapsed": 14 }
```

`index` is the zero-based PNG filename (`35` means `frames/0035.png`). `gameFrame` counts game updates since entering the world, including warmup, using the same counter as the top-level `frames`. `activeStep` is the zero-based index in the scenario's `steps` array; `stepDo` is its verb. `stepElapsed` is the number of game updates since that step began (`0` on its first update). Metadata is sampled when the PNG is saved, so it describes the step active for that drawing, even when recording spans several steps. After all steps finish, `activeStep`, `stepDo` and `stepElapsed` are `null` while remaining captures complete. Multiple `capture` steps share one continuous PNG index.

## Scenarios

A scenario is a list of steps. Example, for a held item that spawns a projectile:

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

Content is looked up by name at runtime (`"ModName/ClassName"`, or a vanilla name like `"CopperPickaxe"`), so the mod under test needs no reference to Terrarium.

| Verb | Effect |
|---|---|
| `teleport` | move the player to tile coordinates |
| `clear_npcs` | remove non-town NPCs |
| `give` / `select` | put an item on the hotbar and select it |
| `use` | hold the left or right mouse button for N frames, aimed at a cursor offset |
| `spawn_projectile` | spawn a projectile with chosen velocity, damage and `ai[]` |
| `wait` | wait N frames |
| `capture` | record a frame every N frames, M times, optionally cropped around the player. It does not block |
| `assert` | check `projectile_count`, `npc_count`, `player_alive`, `item_selected` or `tile_active` |

All arguments and defaults are listed in [skill/terrarium.md](skill/terrarium.md). Example scenarios are in [scenarios/](scenarios/).

Add shared verbs in `Steps/` and register them in `Runtime/Scenario.cs`. Consumer-specific verbs belong in independent adapters registered through `Extensibility/TerrariumExtensions.cs`.

## What a run does

1. Builds Terrarium and the mod under test with `tModLoader.dll -server -build <folder> -tmlsavedirectory <save>`, the same call the tML build targets make. Compile errors stop the run before the game starts.
2. Starts tML with `-nosteam -tmlsavedirectory <save> -skipselect Tester:Arena`. tML loads the mods, picks the character and world by name and enters the world.
3. Terrarium waits about 60 frames, then plays the scenario one frame at a time and reads the back buffer after each drawn frame to write PNGs.
4. It writes `result.json`, then exits the game. A watchdog in `run.py` kills the process if it does not exit in time.

Terrarium does nothing unless the environment variable `TERRARIUM_RUN_DIR` is set, so enabling it in a normal game has no effect. During a run the test character is kept at full life and mana and the world at midday without rain. Before each run, `run.py` puts the pristine Tester and Arena back from `assets/`, so every run starts from the same state, even if tML autosaved the world during an earlier long run.

## Limits

- Single player and isolated local dedicated-server/client tests are supported. The multiplayer runner can exit and reconnect the same copied client character while keeping the local server and passive observer alive. A loopback TCP relay can delay the main client stream and force-close it at a passing checkpoint. IP packet loss/retransmission and real WAN conditions are not simulated.
- Input supports mouse buttons, aiming and horizontal movement. Adapters can register additional namespaced scenario steps.
- Every run is a cold start. Bugs that only appear on the first use after entering a world, such as lazily loaded assets, show up here and are easy to miss in normal play. See [skill/terrarium.md](skill/terrarium.md).
- Windows only so far, and tested with tML `1.4.4.9+2026.09.3.1`. The Steam and Linux or macOS lookup paths in `common.py` are untested.
- `assets/` was made by that tML version. Older tML versions may refuse to load it.

## Repository layout

```
TerrariumCore.cs, build.txt   mod entry and metadata
Runtime/                      scenario execution, context and simulated input
Capture/                      back-buffer recording and capture metadata
Diagnostics/                  optional input, allocation, sync-hook and world-state traces
Fixtures/                     reusable test NPC setup, synchronization and hit tracking
Networking/                   test command routing and client acknowledgements
Extensibility/                public adapter registration and observation APIs
Steps/                        one file per scenario verb
scenarios/                    scenarios bundled with Terrarium
assets/                       the pristine test character (Tester) and world (Arena)
scripts/                      run.py, setup.py, common.py
skill/terrarium.md            instructions for an agent
Docs/Extending.md              adapter, observation and validator contracts
examples/ExampleTestAdapter/   independent extension self-check
```

Extension architecture, multiplayer commands and independent checks: [Docs/Extending.md](Docs/Extending.md).
Directory responsibilities and diagnostic activation: [Docs/Architecture.md](Docs/Architecture.md).

### Reconnect a client

```powershell
python scripts/run_multiplayer.py --no-mod --observer --no-workshop --reconnect-client-scenario MultiplayerSmoke MultiplayerSmoke
```

The first scenario must pass and exit its client process. After `--reconnect-delay` seconds (default 2, bounded to 0..60), the runner starts a new client with the same isolated character against the still-running server. The second scenario has its own result and frames under `reconnected-client/`; both results must pass. `reconnect.json` records the process-exit mode and disconnected delay. Server and observer traces remain continuous. Content cleanup and state expectations belong in consumer scenarios or validators. Active observer scenarios are incompatible with main-client reconnect. This tests a client process exit and rejoin, not abrupt packet loss or a live client's in-process reconnect UI.

### Observer process exit and rejoin

```text
python scripts/run_multiplayer.py --no-mod --observer --no-workshop --observer-scenario ObserverReconnectBefore --reconnect-observer-scenario ObserverReconnectAfter --expect-undamaged-npcs 1 ObserverReconnectSmoke
```

The first observer scenario must pass and exit. Tester and the dedicated server stay online while a new Viewer process rejoins with the same copied character after `--reconnect-delay`. Coordinate scenarios with barriers so Tester stays alive until Viewer completes. This mode requires `--observer-scenario` and cannot combine with `--reconnect-client-scenario`.

Read `observer-test/result.json`, `observer-reconnected/result.json`, `observer-reconnect.json`, the continuous server trace, and both `observer-projectiles.jsonl` and `reconnected-observer-projectiles.jsonl`. Trace clocks belong to their respective processes. All three scenario results must pass. Generic identity/motion checks also apply to the returned observer; each `--expect-unique` type must retain the same identity set across the two observer phases. Missing observations fail that check. Gameplay state decoding stays in external validators. Tracked test NPCs synchronize their actual health and maximum health when a new client joins.

### Inject stream delay or a transport disconnect

```powershell
python scripts/run_multiplayer.py --no-mod --observer --no-workshop --client-latency-ms 60 --client-jitter-ms 25 --disconnect-client-at-checkpoint ready --reconnect-client-scenario MultiplayerSmoke MultiplayerDisconnectSmoke
```

`--client-latency-ms` sets a base delay per direction and `--client-jitter-ms` applies uniform +/- jitter (each 0..1000 ms). `--network-seed` defaults to 1. Only the main client uses the loopback relay; the observer connects directly. It preserves byte contents and TCP ordering, with a bounded queue. `network.json` records byte counts, scheduled delay range, connections and injected disconnects. These values describe stream-chunk scheduling, not measured WAN ping or IP packet behavior.

A scenario can write `{"do":"checkpoint","name":"ready"}` followed by a long wait. The checkpoint is an atomic snapshot under `checkpoints/`, explicitly `completed:false`; it is not `result.json` and never represents a completed scenario. `--disconnect-client-at-checkpoint` requires a passing, nonempty assertion snapshot and `--reconnect-client-scenario`. The runner closes the current transport without a game-level disconnect handshake, stops its owned test client process, then reconnects that copied character. The aggregate report labels the pre-disconnect checkpoint separately from the completed second scenario. This covers transport loss followed by a new client process; the game's in-process reconnect UI is not driven.
