"""Shared helpers for the Terrarium scripts."""
import json
import os
import sys
from pathlib import Path

REPO_DIR = Path(__file__).resolve().parent.parent
MOD_NAME = "TerrariumCore"


def find_tml_dir() -> Path:
    """Locate the tML install: TERRARIUM_TML_DIR, else parse ModSources/tModLoader.targets."""
    env = os.environ.get("TERRARIUM_TML_DIR")
    if env:
        return Path(env)
    targets = REPO_DIR.parent / "tModLoader.targets"
    if targets.exists():
        import re
        m = re.search(r'Import Project="([^"]+)tMLMod\.targets"', targets.read_text(encoding="utf-8"))
        if m:
            return Path(m.group(1))
    sys.exit("Cannot locate tModLoader. Set TERRARIUM_TML_DIR.")


def terrarium_dir(mod_src: Path | None = None) -> Path:
    """Run state lives next to the Terrarium repo so it is shared by every tested mod."""
    return REPO_DIR / ".terrarium"


def save_dir() -> Path:
    return terrarium_dir() / "save"


def tml_command(tml_dir: Path, *args: str) -> list[str]:
    """Same invocation start-tModLoader.bat ends up with, without the busybox wrapper."""
    dotnet = tml_dir / "dotnet" / "dotnet.exe"
    if not dotnet.exists():
        dotnet = tml_dir / "dotnet" / "dotnet"
    return [str(dotnet), "tModLoader.dll", *args]


def tml_env() -> dict:
    env = dict(os.environ)
    env["DOTNET_ROLL_FORWARD"] = "Disable"
    return env


def write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
