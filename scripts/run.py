"""Terrarium orchestrator: build, launch, watchdog, collect results.

    python scripts/run.py --mod-src <path to tested mod> <scenario>
    python scripts/run.py --no-mod <scenario>        # test Terrarium itself, no other mod

Everything lands in .terrarium/runs/<timestamp>/, and .terrarium/runs/latest points to it.
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

from cleanup import add_retention_options, cleanup_runs, policy_from_args
from project import load_project
from common import (MOD_NAME, PLAYER_NAME, REPO_DIR, WORLD_NAME, check_folder_name, find_dependency,
                    ensure_window_config, find_tml_dir, mod_dependencies, restore_test_save, save_dir,
                    terrarium_dir,
                    tml_command, tml_env, write_json)


def prepare_dependencies(tml: Path, src: Path, save: Path, log, provided_mods=()) -> list[str]:
    """Copy the tested mod's modReferences and weakReferences into the isolated save.

    tML needs them both to build the mod and to load it. Returns the names that were found."""
    found, missing = [], []
    (save / "Mods").mkdir(parents=True, exist_ok=True)
    for name in mod_dependencies(src):
        if name in provided_mods:
            continue
        tmod = find_dependency(name, tml)
        if tmod is None:
            missing.append(name)
            continue
        shutil.copyfile(tmod, save / "Mods" / f"{name}.tmod")
        found.append(name)
        log(f"dependency {name}: copied from {tmod}")
    if missing:
        log(f"dependency NOT FOUND: {', '.join(missing)}. Install them from the Workshop, or put their "
            f".tmod files in a folder listed in TERRARIUM_MODS_DIRS.")
    return found + [f"!{m}" for m in missing]


def build_mod(tml: Path, src: Path, save: Path, log) -> bool:
    log(f"== build {src.name}")
    cmd = tml_command(tml, "-server", "-build", str(src), "-tmlsavedirectory", str(save))
    p = subprocess.run(cmd, cwd=tml, env=tml_env(), capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    # Newtonsoft's CS1701 warning repeats once per reference; keep one copy.
    seen, lines = set(), []
    for line in p.stdout.splitlines():
        if line.startswith("warning CS1701"):
            if line in seen:
                continue
            seen.add(line)
        lines.append(line)
    log("\n".join(lines))
    if p.stderr.strip():
        log(p.stderr)
    log(f"exit code {p.returncode}")
    tmod = save / "Mods" / f"{src.name}.tmod"
    # Verified in the spike: compile errors give exit code 1 and "file(line,col): error CSxxxx" lines.
    return p.returncode == 0 and tmod.exists()


def kill_tree(proc: subprocess.Popen) -> None:
    if os.name == "nt":
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)],
                       capture_output=True)
    else:
        proc.kill()


def make_artifacts(run: Path) -> None:
    frames = sorted((run / "frames").glob("*.png"))
    if not frames:
        return
    try:
        from PIL import Image, ImageDraw, ImageFont
    except ImportError:
        print("Pillow missing: pip install -r scripts/requirements.txt (skipping GIF/contact sheet)")
        return
    imgs = [Image.open(f).convert("RGB") for f in frames]
    scale = min(1.0, 480 / imgs[0].width)
    small = [i.resize((max(1, int(i.width * scale)), max(1, int(i.height * scale)))) for i in imgs]
    small[0].save(run / "anim.gif", save_all=True, append_images=small[1:], duration=100, loop=0)

    n = min(12, len(imgs))
    picks = [round(i * (len(imgs) - 1) / max(1, n - 1)) for i in range(n)]
    tw = 480
    th = int(imgs[0].height * tw / imgs[0].width)
    label_height = 32
    cols = 3
    rows = (n + cols - 1) // cols
    sheet = Image.new("RGB", (cols * tw, rows * (th + label_height)), (0, 0, 0))
    font = ImageFont.load_default()
    for i, frame_index in enumerate(picks):
        x, y = (i % cols) * tw, (i // cols) * (th + label_height)
        sheet.paste(imgs[frame_index].resize((tw, th)), (x, y))
        # Use the PNG's actual index, since the sheet samples frames and gaps are possible.
        label = f"f{frames[frame_index].stem}"
        badge = Image.new("RGB", (tw // 2, label_height // 2), (0, 0, 0))
        ImageDraw.Draw(badge).text((4, 1), label, fill="white", font=font)
        sheet.paste(badge.resize((tw, label_height), Image.Resampling.NEAREST), (x, y + th))
    sheet.save(run / "contact_sheet.png")


def write_summary(run: Path, scenario: str, status: str, notes: list[str]) -> None:
    lines = [f"# Terrarium run: {scenario}", "", f"status: **{status}**", ""]
    res = run / "result.json"
    if res.exists():
        try:
            data = json.loads(res.read_text(encoding="utf-8"))
            for a in data.get("asserts", []):
                lines.append(f"- [{'x' if a.get('passed') else ' '}] {a.get('name')}: {a.get('message', '')}")
            for e in data.get("errors", []):
                lines.append(f"- ERROR: {e}")
            lines.append("")
        except json.JSONDecodeError:
            notes.append("result.json is not valid JSON")
    else:
        notes.append("result.json was not written (game never finished the scenario)")
    lines += [f"- {n}" for n in notes]
    nframes = len(list((run / "frames").glob("*.png"))) if (run / "frames").exists() else 0
    lines += ["", f"frames: {nframes}",
              "files: build.log, client.log, result.json, frames/, anim.gif, contact_sheet.png"]
    (run / "summary.md").write_text("\n".join(lines), encoding="utf-8")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("scenario")
    ap.add_argument("--mod-src", type=Path, help="source folder of the mod under test")
    ap.add_argument("--test-mod-src", type=Path, action="append", default=[], help="additional independently built test adapter source (repeatable)")
    ap.add_argument("--no-mod", action="store_true", help="enable only Terrarium")
    ap.add_argument("--timeout", type=int, default=180, help="seconds before the game is killed")
    ap.add_argument("--skip-build", action="store_true")
    ap.add_argument("--no-workshop", action="store_true", help="load only mods copied into the isolated save")
    ap.add_argument("--draw-allocation-trace", action="store_true", help="measure allocations between projectile PreDraw and PostDraw")
    ap.add_argument("--trace-types", help="comma-separated projectile names or Mod/Name filters")
    ap.add_argument("--keep-open", action="store_true", help="do not set up auto-exit watchdog kill")
    ap.add_argument("--keep-save", action="store_true",
                    help="do not restore the pristine Tester and Arena from assets/ before the run")
    add_retention_options(ap)
    ap.add_argument("--no-cleanup", action="store_true", help="disable automatic run history cleanup")
    args = ap.parse_args()
    if not args.mod_src and not args.no_mod:
        ap.error("give --mod-src or --no-mod")
    if args.no_mod and (args.mod_src or args.test_mod_src):
        ap.error("--no-mod cannot be combined with consumer or adapter sources")

    check_folder_name()
    tml = find_tml_dir()
    save = save_dir()
    root = terrarium_dir()
    if not args.no_cleanup:
        cleanup_runs(root / "runs", policy_from_args(args), apply=True)
    run = root / "runs" / datetime.now().strftime("%Y%m%d-%H%M%S")
    (run / "frames").mkdir(parents=True)
    build_log = open(run / "build.log", "w", encoding="utf-8")

    def log(s: str) -> None:
        build_log.write(s + "\n")
        build_log.flush()

    notes: list[str] = []
    def finish(status: str, code: int) -> int:
        build_log.close()
        make_artifacts(run)
        write_summary(run, args.scenario, status, notes)
        latest = root / "runs" / "latest"
        if latest.is_symlink() or latest.is_file():
            latest.unlink()
        elif getattr(os.path, "isjunction", lambda p: False)(latest):
            os.rmdir(latest)  # removes the junction only, never the run it points to
        elif latest.is_dir():
            # leftover plain directory (older pointer-file fallback)
            shutil.rmtree(latest, ignore_errors=True)
        try:
            os.symlink(run, latest, target_is_directory=True)
        except OSError:
            # Windows without symlink privilege: a directory junction needs none.
            subprocess.run(["cmd", "/c", "mklink", "/J", str(latest), str(run)],
                           capture_output=True)
        print((run / "summary.md").read_text(encoding="utf-8"))
        print(f"\nresults: {run}")
        if not args.no_cleanup:
            cleanup_runs(root / "runs", policy_from_args(args), protect=[run], apply=True)
        return code

    mods = [REPO_DIR]
    mod_names = [MOD_NAME]
    if args.mod_src:
        mods.append(args.mod_src.resolve())
        mod_names.append(args.mod_src.resolve().name)
    test_mods, project_env = load_project(args.mod_src.resolve() if args.mod_src else None, args.test_mod_src)
    mods.extend(test_mods)
    mod_names.extend(source.name for source in test_mods)
    write_json(run / "run-manifest.json", {"scenario": args.scenario, "source_mods": [str(m) for m in mods],
                                           "test_adapters": [str(m) for m in test_mods], "requested_mods": mod_names})

    # 0. a known starting state: put the pristine Tester and Arena back, so an autosave or an
    #    earlier run can never change what this run starts from
    if args.keep_save:
        restore_test_save(force=False)
    else:
        restore_test_save(force=True)

    # 1. dependencies of the tested mod, then build
    dep_names: list[str] = []
    for source in mods[1:]:
        for d in prepare_dependencies(tml, source, save, log, provided_mods=mod_names):
            if d.startswith("!"):
                notes.append(f"dependency {d[1:]} not found, see build.log")
            else:
                dep_names.append(d)
    if not args.skip_build:
        for m in mods:
            if not build_mod(tml, m, save, log):
                notes.append(f"build failed for {m.name}, see build.log")
                print((run / "build.log").read_text(encoding="utf-8"))
                return finish("build-failed", 3)
    write_json(save / "Mods" / "enabled.json", dep_names + mod_names)

    # 2. launch
    # The server-side build can rewrite config defaults, so merge after all builds.
    ensure_window_config(tml)
    env = tml_env()
    env.update(project_env)
    env["TERRARIUM_RUN_DIR"] = str(run)
    env["TERRARIUM_SCENARIO"] = args.scenario
    if args.draw_allocation_trace:
        env["TERRARIUM_DRAW_ALLOCATION_TRACE"] = str(run / "draw-allocations.jsonl")
    if args.trace_types:
        env["TERRARIUM_TRACE_TYPES"] = args.trace_types
    if args.mod_src:
        env["TERRARIUM_SCENARIO_DIR"] = str(args.mod_src.resolve() / "TerrariumTests")
    # LaunchInitializer: "-skipselect Player:World" picks both by name once mods have loaded
    # and calls WorldGen.playWorld() (-player/-world on the client only matter for -join).
    cmd = tml_command(tml, "-nosteam", "-tmlsavedirectory", str(save),
                      "-skipselect", f"{PLAYER_NAME}:{WORLD_NAME}")
    if args.no_workshop:
        cmd.extend(["-steamworkshopfolder", "none"])
    t0 = time.time()
    proc = subprocess.Popen(cmd, cwd=tml, env=env,
                            stdout=open(run / "stdout.log", "w"), stderr=subprocess.STDOUT)

    # 3. watchdog
    timed_out = False
    while proc.poll() is None:
        if time.time() - t0 > args.timeout:
            timed_out = True
            kill_tree(proc)
            break
        time.sleep(0.5)
    code = proc.wait()

    # 4. collect
    # Verified: -tmlsavedirectory does not move logs; they stay in <tML install>/tModLoader-Logs
    # and client.log is rewritten on every launch, so right after our run it is ours.
    client_log = tml / "tModLoader-Logs" / "client.log"
    if client_log.exists():
        shutil.copy(client_log, run / "client.log")
    if timed_out:
        notes.append(f"timeout after {args.timeout}s, game was killed")
        return finish("timeout", 4)
    notes.append(f"game exit code {code}")
    res = run / "result.json"
    if not res.exists():
        return finish("no-result", 5)
    ok = json.loads(res.read_text(encoding="utf-8")).get("success", False)
    return finish("passed" if ok else "failed", 0 if ok else 1)


if __name__ == "__main__":
    sys.exit(main())
