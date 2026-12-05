"""One-command setup for Terrarium. Safe to run again.

    python scripts/setup.py                 # check everything, prepare the save, run the Smoke self-check
    python scripts/setup.py --skip-check    # same, without starting the game
    python scripts/setup.py --reset         # also put the pristine Tester and Arena back

Exit code 0 means Terrarium is ready to use.
"""
import argparse
import subprocess
import sys
from pathlib import Path

from common import (REPO_DIR, check_folder_name, ensure_window_config, find_tml_dir, restore_test_save,
                    save_dir, terrarium_dir)

MIN_PYTHON = (3, 10)


def step(ok: bool, text: str) -> None:
    print(f"[{'ok' if ok else 'FAIL'}] {text}")


def ensure_pillow() -> bool:
    try:
        import PIL  # noqa: F401
        return True
    except ImportError:
        pass
    print("Pillow is missing, installing it with pip (needed for anim.gif and contact_sheet.png)")
    r = subprocess.run([sys.executable, "-m", "pip", "install", "-r", str(REPO_DIR / "scripts" / "requirements.txt")])
    return r.returncode == 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--skip-check", action="store_true", help="do not start the game for the Smoke self-check")
    ap.add_argument("--reset", action="store_true", help="restore the pristine Tester and Arena")
    args = ap.parse_args()

    if sys.version_info < MIN_PYTHON:
        step(False, f"Python {MIN_PYTHON[0]}.{MIN_PYTHON[1]} or newer is required, this is {sys.version.split()[0]}")
        return 1
    step(True, f"Python {sys.version.split()[0]}")

    check_folder_name()
    step(True, f"folder name {REPO_DIR.name} matches the mod name")

    if not ensure_pillow():
        step(False, "could not install Pillow, run: pip install -r scripts/requirements.txt")
        return 1
    step(True, "Pillow")

    tml = find_tml_dir()
    step(True, f"tModLoader at {tml}")

    save = save_dir()
    save.mkdir(parents=True, exist_ok=True)
    updated = ensure_window_config(tml)
    written = restore_test_save(force=args.reset)
    step(True, f"isolated save at {save} (config {'updated' if updated else 'already configured'}, "
               f"{'restored ' + ', '.join(written) if written else 'Tester and Arena already present'})")
    print(f"       run state: {terrarium_dir()}")

    if args.skip_check:
        print("\nSkipped the self-check. Run: python scripts/run.py --no-mod Smoke")
        return 0

    print("\nSelf-check: building Terrarium and running the Smoke scenario. A game window opens for about half a minute.")
    r = subprocess.run([sys.executable, str(Path(__file__).with_name("run.py")), "--no-mod", "Smoke"])
    step(r.returncode == 0, "Smoke scenario")
    if r.returncode != 0:
        print("\nThe self-check failed. Read .terrarium/runs/latest/summary.md, build.log and client.log.")
        return 1
    print("\nTerrarium is ready. Next: python scripts/run.py --mod-src <your mod folder> <scenario>")
    return 0


if __name__ == "__main__":
    sys.exit(main())
