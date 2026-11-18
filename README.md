# Terrarium: Agent-in-the-Loop Framework for TModLoader Developers

Terrarium lets a coding agent (or you) test a tModLoader mod in the real game with one command. It builds the mod, starts tML with an isolated test character and world, plays a JSON scenario, then writes screenshots, an animated GIF, logs and assertion results to disk and closes the game. The agent reads the results and keeps editing. Nobody has to press Build + Reload or walk into a world by hand.

The mod under test needs no test code and no dependency on Terrarium. Only a folder of scenario files, `TerrariumTests/*.json`, is added to it.

```
python scripts/run.py --mod-src ../MyMod MyScenario
```

```
# Terrarium run: SunbringerFlagSwing
status: **passed**
- [x] flag projectile exists while held: count=1
frames: 40
```

## Requirements

- Windows and a tModLoader install (Steam). The tML dotnet bundled with it is used. Developed against tML `1.4.4.9+2026.09.3.1`.
- Python 3.12 or newer.
- `pip install -r scripts/requirements.txt` (Pillow, for the GIF and contact sheet).

There is no prebuilt `.tmod`. A `.tmod` is tied to one tML version, so Terrarium is built from source with your own tML.

## Install

1. Clone into your tML `ModSources` folder. The folder name must be `TerrariumCore`, the same as the mod name:

   ```
   cd <tModLoader save folder>/ModSources
   git clone https://github.com/sanshiki/Terrarium.git TerrariumCore
   ```

2. Install the Python dependency:

   ```
   pip install -r TerrariumCore/scripts/requirements.txt
   ```

3. Prepare the isolated save once:

   ```
   python TerrariumCore/scripts/setup.py --launch
   ```

   This creates `TerrariumCore/.terrarium/save/` and opens tML in it. In that window create a character named **Tester** and a small, flat world named **Arena**. Put the items you want to test in the character's inventory. Then close the game. This save is separate from your normal one and holds only Terrarium and the mod under test, so your other mods and worlds are never touched.

4. For agents: copy `skill/terrarium.md` to `.claude/skills/terrarium/SKILL.md` in the project you are working on, or into your user-level skills folder.

The tML location is read from `ModSources/tModLoader.targets`. Set `TERRARIUM_TML_DIR` to override it.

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

A scenario name is looked up in `<mod-src>/TerrariumTests/` and then in Terrarium's own `scenarios/`.

Exit codes: `0` passed, `1` failed assertion or scenario error, `2` test character or world missing, `3` build failed (the game is not started), `4` timeout, `5` the game exited without a result.

Results go to `.terrarium/runs/<timestamp>/`, and `.terrarium/runs/latest` points at the newest:

| File | Content |
|---|---|
| `summary.md` | status and one line per assertion |
| `result.json` | the same, structured |
| `frames/NNNN.png` | captured frames |
| `anim.gif` | the frames as an animation |
| `contact_sheet.png` | up to 12 evenly spaced frames in one image |
| `build.log` | tML build output, including compile errors with file and line |
| `client.log` | the game log of this run |

While a run is in progress, leave the game window alone. Runs share one save, so run them one at a time.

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

To add a verb, create a class in `Steps/` that derives from `Step`, and register its name in `Scenario.cs`.

## What a run does

1. Builds Terrarium and the mod under test with `tModLoader.dll -server -build <folder> -tmlsavedirectory <save>`, the same call the tML build targets make. Compile errors stop the run before the game starts.
2. Starts tML with `-nosteam -tmlsavedirectory <save> -skipselect Tester:Arena`. tML loads the mods, picks the character and world by name and enters the world.
3. Terrarium waits about 60 frames, then plays the scenario one frame at a time and reads the back buffer after each drawn frame to write PNGs.
4. It writes `result.json`, then exits the game. A watchdog in `run.py` kills the process if it does not exit in time.

Terrarium does nothing unless the environment variable `TERRARIUM_RUN_DIR` is set, so enabling it in a normal game has no effect. During a run the test character is kept at full life and mana and the world at midday without rain. Neither the character nor the world is saved, so each run starts from the same state.

## Limits

- Single player only. Multiplayer (host and client decisions, sync) is planned as a later stage.
- Input is limited to holding the left or right mouse button and aiming the cursor.
- Every run is a cold start. Bugs that only appear on the first use after entering a world, such as lazily loaded assets, show up here and are easy to miss in normal play. See [skill/terrarium.md](skill/terrarium.md).
- Windows only so far, and tested with tML `1.4.4.9+2026.09.3.1`.

## Repository layout

```
TerrariumCore.cs, build.txt   mod entry and metadata
TerrariumSystem.cs            loads the scenario, runs steps per frame, writes the result, exits the game
TerrariumPlayer.cs            simulated use button and cursor
Capture.cs                    back-buffer frame recording
Scenario.cs                   step base class, verb registry, JSON loading
Steps/                        one file per scenario verb
scenarios/                    scenarios bundled with Terrarium
scripts/                      run.py, setup.py, common.py
skill/terrarium.md            instructions for an agent
Docs/                         design notes (Chinese)
```

Design background and decisions: [Docs/Terrarium-agent-in-the-loop-workflow.md](Docs/Terrarium-agent-in-the-loop-workflow.md).
