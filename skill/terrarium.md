---
name: terrarium
description: Build a tModLoader mod, run it in a real game with a scripted JSON scenario, and read back screenshots, a GIF, logs and assertion results. Use it after changing gameplay or visual code in a tML mod, or when the user asks to test, run, screenshot or verify a mod in game.
---

# Terrarium test loop

Terrarium builds your mod with tML, starts the game with an isolated test character and world, plays a JSON scenario (give an item, hold use, wait, capture, assert) and writes the results to disk. You read the results and keep editing. No one has to click Build + Reload or enter a world.

## Run

From the Terrarium repo (the folder cloned to `tModLoader/ModSources/TerrariumCore`):

```
python scripts/run.py --mod-src <path to the mod under test> <scenario>
```

- `<scenario>` is a file name without `.json`. It is looked up in `<mod-src>/TerrariumTests/` first, then in Terrarium's own `scenarios/`. A path to a json file also works.
- `--no-mod` tests Terrarium alone (for example `Smoke`).
- `--timeout <seconds>` kills the game when it hangs. Default 180.
- `--skip-build` reuses the `.tmod` files from the last build.

A run takes roughly 20 to 60 seconds. It opens a 1280x720 game window and closes it by itself. Do not close or click the window while it runs.

Do not use `dotnet build` to validate. The run builds through tML's own `-build`, which is the authority for this project.

## Read the result

Everything is in `.terrarium/runs/latest/` (a link to the newest `.terrarium/runs/<timestamp>/`). Read in this order:

1. The exit code and `summary.md`: status and one line per assertion.
2. `contact_sheet.png`: up to 12 evenly spaced frames. Look at it before claiming a visual change works.
3. `frames/NNNN.png` for the full-size frame you care about. `anim.gif` is the same frames as an animation.
4. `build.log`, `client.log`, `result.json` when something failed.

| Exit code | Status | Meaning and where to look |
|---|---|---|
| 0 | passed | all assertions passed, no errors |
| 1 | failed | an assertion failed or the scenario threw. `summary.md`, `result.json`, `client.log` |
| 2 | setup-incomplete | test character `Tester` or world `Arena` missing. Tell the user to run `python scripts/setup.py --launch` and create them once |
| 3 | build-failed | compile error with file and line in `build.log`. The game was not started |
| 4 | timeout | the game was killed. `client.log`, `stdout.log` |
| 5 | no-result | the game exited without writing `result.json`, usually a crash. `client.log` |

Passing assertions do not prove the picture is right. An assertion that a projectile exists says nothing about whether it is drawn. Check the frames.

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
| `use` | `frames` (30), `aim` ([160,0]), `follow`, `aim_world`, `release` (true) | hold the use button |
| `spawn_projectile` | `type`, `offset` ([0,-48]), `velocity`, `damage`, `knockback`, `ai` | spawn a projectile near the player |
| `wait` | `frames` (30) | do nothing |
| `capture` | `every` (1), `count` (1), `crop` ([w,h], optional) | start recording, then continue immediately |
| `assert` | `name`, `check`, see below | record pass or fail, the run continues |

Details that matter:

- `aim` is the cursor offset from the player centre in pixels, fixed when the step starts. Use `"follow": true` to keep it relative to the moving player, or `aim_world` ([x, y] in tiles) for an absolute point.
- `"release": false` keeps the use button down after the step, so a following `assert` sees the item mid-hold. Input is released when the run ends.
- `capture` does not wait. Put `use` and `wait` steps after it so the frames cover the action. The run ends when all steps are done and the recorder has written its last frame. `crop` centres on the player and ignores zoom.
- `assert` checks: `projectile_count` (`type`, `min`, `max`), `npc_count` (`min`, `max`), `player_alive`, `item_selected` (`item`), `tile_active` (`offset` in pixels from the player now, or the last `use` aim target when omitted; `active` true by default).
- The test character is kept at full life and mana, and the world is held at midday with no rain. The world and character files are never saved, so every run starts from the same state, even after digging or chopping.

## Limits

- Single player only. Multiplayer is not covered yet.
- There is no key or mouse simulation beyond holding the use button and aiming the cursor. Other verbs are added to `Steps/` on demand, one file per verb, and registered in `Scenario.cs`.
- Do not run two runs at once. They share one save and one tML log.
- `tModLoader-Logs/client.log` in the tML install is rewritten on each launch. `run.py` copies it into the run folder, so read the copy.
