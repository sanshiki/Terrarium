# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project state

TerrariumCore is a tModLoader (tML) mod, author Sanshiki, currently at the freshly generated skeleton stage (version 0.1). [TerrariumCore.cs](TerrariumCore.cs) holds an empty `Mod` subclass, and the `Terrarium/` directory is empty. Almost everything in [Docs/Terrarium-agent-in-the-loop-workflow.md](Docs/Terrarium-agent-in-the-loop-workflow.md) (written in Chinese) is a plan, not existing code. Read that document before adding features. It records the confirmed decisions and the implementation order.

## Purpose

Terrarium is an "agent-in-the-loop" test harness for other tML mods. An agent edits a mod, runs one command, and the game builds, launches headless-ish with an isolated test player and world, runs a JSON scenario, then writes screenshots, GIFs, logs and `result.json` to local disk for the agent to read. TerrariumCore is the in-game half. It reads scenarios, drives steps frame by frame, captures frames and exits the game. A Python orchestrator (`scripts/run.py`, also planned) does the building, launching and result collection.

Design constraints from the doc that affect any code you write:
- Terrarium is a standalone mod, decoupled from the mod under test. The tested mod gets no test code. Access it by name at runtime (`ModContent.Find<...>("<ModName>/<Name>")`), with no compile-time dependency.
- It must do nothing unless the env var `TERRARIUM_RUN_DIR` is set, so normal play has zero overhead. The scenario name comes from `TERRARIUM_SCENARIO`.
- Runs use an isolated tML save directory (`-tmlsavedirectory`) with only Terrarium and the tested mod enabled. The existing save at `D:\Wu Zifei\Documents\My Games\Terraria\tModLoader` has many unrelated mods and must not be reused.
- Planned layout: `TerrariumSystem.cs` (ModSystem, scenario execution), `TerrariumPlayer.cs` (ModPlayer, simulated input), `Steps/*.cs` (one file per scenario verb), `Capture.cs` (back-buffer screenshots). Scripts are planned under `scripts/`.
- Distribution is source only. Developers clone into `tModLoader/ModSources/TerrariumCore` and build with their own tML, because `.tmod` files are tied to the tML version.
- Command-line flags of `tModLoader.dll` (`-build`, `-nosteam`, `-skipselect`, `-player`, `-world`, `-tmlsavedirectory`, `-autoshutdown`, etc.) were only confirmed to exist as strings. Their semantics are unverified, and the doc's step 1 is a spike to test them. Do not assume how they behave.

## Build and run

- The project builds through tML, not plain `dotnet build`. [TerrariumCore.csproj](TerrariumCore.csproj) imports `..\tModLoader.targets`, which tML places in `ModSources/`. The doc says the tML `-build` is authoritative for this project. If `-build` fails, the fallback is `dotnet build` with `tMLMod.targets`.
- Normal workflow: in-game, Workshop → Develop Mods → Build + Reload. [Properties/launchSettings.json](Properties/launchSettings.json) defines profiles that start tML or the tML server through `$(DotNetName)`, `$(tMLPath)` and `$(tMLSteamPath)`, which come from `tModLoader.targets`.
- tML install in the doc: `E:\SteamLibrary\steamapps\common\tModLoader`, version `1.4.4.9+2026.09.3.1`, with its own bundled dotnet. Python 3.13 is available. ffmpeg is not installed, so no video output.
- There are no tests or linters configured yet.

## Repo notes

- [build.txt](build.txt) holds the mod metadata (`displayName`, `author`, `version`). [description.txt](description.txt) is still the template placeholder. [Localization/en-US_Mods.TerrariumCore.hjson](Localization/en-US_Mods.TerrariumCore.hjson) is empty.
- [.gitignore](.gitignore) excludes `bin/`, `obj/`, `.claude/`, `.cursor/`, `.roo/`, `trash/`, `tmp/`, `Scripts/__pycache__/` and the `.lscache` file.
- Namespace and root class are `TerrariumCore`. The tML mod name must match the folder and csproj name.

## Git and version management

- Remote is `origin` (`https://github.com/sanshiki/Terrarium.git`), default branch `main`. Do small feature or fix work on a short-lived branch (`feat/<topic>`, `fix/<topic>`) and merge into `main`. Direct commits to `main` are fine for docs and trivial changes.
- Commit messages use Conventional Commits: `feat:`, `fix:`, `docs:`, `refactor:`, `chore:`, each with a short imperative summary (for example `feat: add teleport scenario step`). Keep one logical change per commit.
- The mod version lives only in `version` in [build.txt](build.txt), using `MAJOR.MINOR` (currently `0.1`). Change it only in a dedicated `chore: release vX.Y` commit, then tag that commit `vX.Y`. Do not bump it in feature commits.
- Never commit build output or local state: `bin/`, `obj/`, `.claude/`, `tmp/`, `trash/`, `.terrarium/`, `.tmod` files, test saves. Check `git status` before staging, and stage files by name instead of `git add -A`.
- Do not force-push, rewrite history on `main`, or push tags without the user's explicit request. Commit or push only when asked.
