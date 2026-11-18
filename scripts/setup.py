"""One-time preparation of the isolated tML save used by Terrarium runs.

    python scripts/setup.py            # create .terrarium/save and its config.json
    python scripts/setup.py --launch   # also open tML in that save so you can create Tester / Arena
"""
import argparse
import subprocess

from common import find_tml_dir, save_dir, tml_command, tml_env, write_json

WINDOW_CONFIG = {
    "Fullscreen": False,
    "WindowBorderless": False,
    "WindowMaximized": False,
    "DisplayWidth": 1280,
    "DisplayHeight": 720,
    "VolumeSound": 0.0,
    "VolumeAmbient": 0.0,
    "VolumeMusic": 0.0,
    "AutoPause": False,
    "Language": "en-US",
}

PLAYER_NAME = "Tester"
WORLD_NAME = "Arena"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--launch", action="store_true", help="open tML in the isolated save")
    args = ap.parse_args()

    save = save_dir()
    (save / "Players").mkdir(parents=True, exist_ok=True)
    (save / "Worlds").mkdir(parents=True, exist_ok=True)
    cfg = save / "config.json"
    if not cfg.exists():
        write_json(cfg, WINDOW_CONFIG)
        print(f"wrote {cfg}")
    else:
        print(f"kept existing {cfg}")

    plr = save / "Players" / f"{PLAYER_NAME}.plr"
    wld = save / "Worlds" / f"{WORLD_NAME}.wld"
    print(f"player {PLAYER_NAME}: {'OK' if plr.exists() else 'MISSING'} ({plr})")
    print(f"world  {WORLD_NAME}: {'OK' if wld.exists() else 'MISSING'} ({wld})")
    if plr.exists() and wld.exists():
        return

    print(
        "\nCreate the test character and world once:\n"
        f"  - character named '{PLAYER_NAME}' (journey or any mode; give it the items you want to test)\n"
        f"  - small flat world named '{WORLD_NAME}'; no enemies, fixed daytime\n"
        "Run again with --launch to open the game in the isolated save."
    )
    if args.launch:
        tml = find_tml_dir()
        cmd = tml_command(tml, "-nosteam", "-tmlsavedirectory", str(save))
        subprocess.Popen(cmd, cwd=tml, env=tml_env())


if __name__ == "__main__":
    main()
