# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Purpose

TerrariumCore (displayed as "Terrarium Core", author Sanshiki, version 0.1) is an "agent-in-the-loop" test harness for other tModLoader (tML) mods. One command builds the mod under test, starts tML with an isolated test character and world, plays a JSON scenario, writes screenshots, a GIF, logs and `result.json` to disk, and closes the game. The single-player loop works end to end.

- [README.md](README.md) is the user-facing guide: install, `run.py` options, exit codes, result files, what a run does.
- [skill/terrarium.md](skill/terrarium.md) is the agent skill that users copy into their projects. It holds the full verb and argument reference and the cold-start caveats. Keep it in sync when verbs, arguments, options or exit codes change.
- [Docs/Terrarium-agent-in-the-loop-workflow.md](Docs/Terrarium-agent-in-the-loop-workflow.md) (Chinese) holds the original design decisions and plan. Parts of it describe things before they were built, so trust the code where they differ.

## Architecture

In-game half (C#, namespace `TerrariumCore`):
- [TerrariumSystem.cs](TerrariumSystem.cs): `ModSystem`. Enabled only when `TERRARIUM_RUN_DIR` is set. Waits 60 frames after entering the world, loads the scenario, runs one step per `PostUpdateEverything`, keeps the tester at full life and mana at midday, writes `result.json` and exits the game (with a 10-second `Environment.Exit` backstop).
- [Scenario.cs](Scenario.cs): `Step` base class (`Begin` once, `Tick` each frame until it returns true), `RunContext`, the verb registry, scenario file lookup, and name resolution for `"Mod/Name"` or vanilla IDs.
- [TerrariumPlayer.cs](TerrariumPlayer.cs): `ModPlayer` that simulates mouse buttons and cursor.
- [Capture.cs](Capture.cs): `Recorder`, which reads the back buffer in `Main.OnPostDraw` and writes PNGs.
- [Steps/](Steps/): one file per verb. To add a verb, derive from `Step` and register it in `Scenario.Verbs`.

Orchestrator half (Python 3.10+, Pillow):
- [scripts/setup.py](scripts/setup.py): finds tML, prepares the isolated save, builds Terrarium, runs the `Smoke` self-check.
- [scripts/run.py](scripts/run.py): builds, restores the pristine save, copies dependency mods, launches the game with a watchdog, collects logs, makes `anim.gif`, `contact_sheet.png` and `summary.md`.
- [scripts/common.py](scripts/common.py): tML discovery, paths, window config, dependency lookup.

Environment variables: `TERRARIUM_RUN_DIR`, `TERRARIUM_SCENARIO`, `TERRARIUM_SCENARIO_DIR` are set by `run.py` for the game. `TERRARIUM_TML_DIR`, `TERRARIUM_HOME`, `TERRARIUM_MODS_DIRS` are user overrides for the scripts.

Other content: [scenarios/](scenarios/) (`Smoke`, `VanillaTools`), [assets/](assets/) (pristine `Tester` player and `Arena` world, made with tML `1.4.4.9+2026.09.3.1`; do not edit them).

## Design constraints

- Terrarium is decoupled from the mod under test. That mod gets no test code and no compile-time reference. Access its content by name at runtime (`ModContent.Find<...>("<ModName>/<Name>")`). Its scenarios live in `<mod-src>/TerrariumTests/*.json`.
- Terrarium must do nothing unless `TERRARIUM_RUN_DIR` is set, so normal play has zero overhead.
- Runs use the isolated save at `.terrarium/save` (or `$TERRARIUM_HOME/save`) via `-tmlsavedirectory`, with only Terrarium, the mod under test and its dependencies enabled. Never point a run at the real save `D:\Wu Zifei\Documents\My Games\Terraria\tModLoader`, which holds many unrelated mods.
- Distribution is source only, because a `.tmod` is tied to the tML version. The clone folder must be named `TerrariumCore`, since tML takes the mod name from the folder.
- Single player only. Multiplayer is a planned later stage.

## Build and run

- Build through tML, not plain `dotnet build`. `run.py` calls `tModLoader.dll -server -build <folder> -tmlsavedirectory <save>`, which is the authority for this project. [TerrariumCore.csproj](TerrariumCore.csproj) imports `..\tModLoader.targets` for IDE use.
- Verify changes with a real run: `python scripts/run.py --no-mod Smoke` for Terrarium alone, or `--mod-src <path> <scenario>` against a mod. A run opens a 1280x720 window for 20 to 60 seconds; runs must not overlap because they share one save and one tML log. Results land in `.terrarium/runs/latest/`.
- `build.txt` has `buildIgnore` for `assets/`, `scripts/`, `scenarios/`, `skill/`, `Docs/`, `.terrarium/` and `*.md`, so these stay out of the `.tmod`. Update it when adding non-mod folders.
- Local environment: tML at `E:\SteamLibrary\steamapps\common\tModLoader`, version `1.4.4.9+2026.09.3.1`, with its bundled dotnet. Python 3.13. No ffmpeg, so no video output.
- There are no unit tests or linters. The `Smoke` and `VanillaTools` scenarios are the regression checks.

## Repo notes

- [description.txt](description.txt) is still the template placeholder. [Localization/en-US_Mods.TerrariumCore.hjson](Localization/en-US_Mods.TerrariumCore.hjson) is empty.
- [.gitignore](.gitignore) excludes `bin/`, `obj/`, `.claude/`, `.cursor/`, `.roo/`, `trash/`, `tmp/`, `.terrarium/`, `__pycache__/` and the `.lscache` file.

## Git and version management

- Remote is `origin` (`https://github.com/sanshiki/Terrarium.git`), default branch `main`. Do small feature or fix work on a short-lived branch (`feat/<topic>`, `fix/<topic>`) and merge into `main`. Direct commits to `main` are fine for docs and trivial changes.
- Commit messages use Conventional Commits: `feat:`, `fix:`, `docs:`, `refactor:`, `chore:`, each with a short imperative summary (for example `feat: add teleport scenario step`). Keep one logical change per commit.
- The mod version lives only in `version` in [build.txt](build.txt), using `MAJOR.MINOR` (currently `0.1`). Change it only in a dedicated `chore: release vX.Y` commit, then tag that commit `vX.Y`. Do not bump it in feature commits.
- Never commit build output or local state: `bin/`, `obj/`, `.claude/`, `tmp/`, `trash/`, `.terrarium/`, `.tmod` files, test saves (the files in `assets/` are the intended exception). Check `git status` before staging, and stage files by name instead of `git add -A`.
- Do not force-push, rewrite history on `main`, or push tags without the user's explicit request. Commit or push only when asked.
