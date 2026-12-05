"""Shared helpers for the Terrarium scripts."""
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

REPO_DIR = Path(__file__).resolve().parent.parent
MOD_NAME = "TerrariumCore"
PLAYER_NAME = "Tester"
WORLD_NAME = "Arena"
TML_WORKSHOP_APP_ID = "1281930"

# Files that make up the pristine test character and world, shipped in assets/.
SAVE_FILES = {
    "Players": [f"{PLAYER_NAME}.plr", f"{PLAYER_NAME}.tplr"],
    "Worlds": [f"{WORLD_NAME}.wld", f"{WORLD_NAME}.twld"],
}


def check_folder_name() -> None:
    """tML takes the mod name from the folder name, so a clone under another name will not load."""
    if REPO_DIR.name != MOD_NAME:
        sys.exit(f"This folder is named '{REPO_DIR.name}' but must be named '{MOD_NAME}': "
                 f"tML uses the folder name as the mod name. Rename or re-clone it as {MOD_NAME}.")


def _is_tml_dir(p: Path) -> bool:
    return (p / "tModLoader.dll").exists() and (p / "dotnet").exists()


def _steam_library_roots() -> list[Path]:
    """Every Steam library folder we can find, best effort."""
    roots: list[Path] = []
    steam_dirs: list[Path] = []
    if os.name == "nt":
        try:
            import winreg
            for hive, key in ((winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam"),
                              (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Valve\Steam")):
                try:
                    with winreg.OpenKey(hive, key) as k:
                        value = winreg.QueryValueEx(k, "SteamPath" if hive == winreg.HKEY_CURRENT_USER
                                                    else "InstallPath")[0]
                        steam_dirs.append(Path(value))
                except OSError:
                    pass
        except ImportError:
            pass
        for env in ("ProgramFiles(x86)", "ProgramFiles"):
            if os.environ.get(env):
                steam_dirs.append(Path(os.environ[env]) / "Steam")
    else:
        home = Path.home()
        steam_dirs += [home / ".steam" / "steam", home / ".local" / "share" / "Steam",
                       home / "Library" / "Application Support" / "Steam"]
    for steam in steam_dirs:
        roots.append(steam)
        vdf = steam / "steamapps" / "libraryfolders.vdf"
        if vdf.exists():
            for m in re.finditer(r'"path"\s+"([^"]+)"', vdf.read_text(encoding="utf-8", errors="replace")):
                roots.append(Path(m.group(1).replace("\\\\", "\\")))
    return roots


def find_tml_dir() -> Path:
    """TERRARIUM_TML_DIR, else ModSources/tModLoader.targets, else the Steam libraries."""
    tried: list[str] = []
    env = os.environ.get("TERRARIUM_TML_DIR")
    if env:
        if _is_tml_dir(Path(env)):
            return Path(env)
        sys.exit(f"TERRARIUM_TML_DIR={env} does not contain tModLoader.dll and a dotnet folder.")

    targets = REPO_DIR.parent / "tModLoader.targets"
    if targets.exists():
        m = re.search(r'Import Project="([^"]+)tMLMod\.targets"', targets.read_text(encoding="utf-8"))
        if m:
            tried.append(m.group(1))
            if _is_tml_dir(Path(m.group(1))):
                return Path(m.group(1))

    for root in _steam_library_roots():
        cand = root / "steamapps" / "common" / "tModLoader"
        tried.append(str(cand))
        if _is_tml_dir(cand):
            return cand

    sys.exit("Cannot find a tModLoader install. Install it from Steam, or set TERRARIUM_TML_DIR to the folder "
             "that contains tModLoader.dll. Looked in:\n  " + "\n  ".join(tried or ["(no Steam install found)"]))


def terrarium_dir() -> Path:
    """Run state. TERRARIUM_HOME moves it out of the repo (for example into the user's home folder)."""
    env = os.environ.get("TERRARIUM_HOME")
    return Path(env) if env else REPO_DIR / ".terrarium"


def save_dir() -> Path:
    return terrarium_dir() / "save"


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


def tml_startup_config(tml: Path) -> dict:
    """Read the installed build identifier, using the same fields as tML's BuildInfo.

    FileVersion is Terraria's version; ProductVersion contains the tML version and preview SHA.
    Pass the path through the environment so spaces and PowerShell metacharacters stay literal.
    """
    env = dict(os.environ, TERRARIUM_TML_ASSEMBLY=str(tml / "tModLoader.dll"))
    powershell = shutil.which("pwsh") or ("powershell.exe" if os.name == "nt" else "pwsh")
    try:
        result = subprocess.run(
            [powershell, "-NoProfile", "-NonInteractive",
             "-Command", "[System.Diagnostics.FileVersionInfo]::GetVersionInfo($env:TERRARIUM_TML_ASSEMBLY).ProductVersion"],
            env=env, capture_output=True, text=True, check=True, timeout=30)
    except (OSError, subprocess.SubprocessError) as e:
        sys.exit(f"Cannot read tML build information from {tml / 'tModLoader.dll'}: {e}")
    identifier = result.stdout.strip()
    # Example: 1.4.4.9+2026.10.3.1|2026.10|stable|Stable|<sha>|<build date>
    parts = identifier.partition("+")[2].split("|")
    if len(parts) != 6 or not re.fullmatch(r"\d+\.\d+(?:\.\d+){0,2}", parts[0]):
        sys.exit(f"Unrecognized tML build identifier in {tml / 'tModLoader.dll'}: {identifier!r}")
    settings = {
        "ShowNewUpdatedModsInfo": False,
        "SeenFirstLaunchModderWelcomeMessage": True,
        "LastLaunchedTModLoaderVersion": parts[0],
        "LastPreviewFreezeNotificationSeen": ".".join(parts[0].split(".")[:2]),
    }
    if parts[3].lower() == "preview" and parts[4] != "unknown":
        settings["LastLaunchedTModLoaderAlphaSha"] = parts[4]
    return settings


def ensure_window_config(tml: Path) -> bool:
    """Merge automation settings into the isolated config. Return True if it changed."""
    cfg = save_dir() / "config.json"
    existing = json.loads(cfg.read_text(encoding="utf-8-sig")) if cfg.exists() else {}
    merged = {**existing, **WINDOW_CONFIG, **tml_startup_config(tml)}
    if merged != existing:
        write_json(cfg, merged)
        return True
    return False


def restore_test_save(force: bool = True) -> list[str]:
    """Copy the pristine Tester and Arena from assets/ into the isolated save.

    With force=False only missing files are copied. Returns the names that were written."""
    written = []
    for folder, names in SAVE_FILES.items():
        dest_dir = save_dir() / folder
        dest_dir.mkdir(parents=True, exist_ok=True)
        for name in names:
            src = REPO_DIR / "assets" / name
            if not src.exists():
                sys.exit(f"Missing {src}. The repository checkout is incomplete.")
            dest = dest_dir / name
            if force or not dest.exists():
                shutil.copyfile(src, dest)
                written.append(name)
    return written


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


def read_build_txt(src: Path) -> dict:
    out = {}
    f = src / "build.txt"
    if f.exists():
        for line in f.read_text(encoding="utf-8-sig").splitlines():
            if "=" in line:
                k, v = line.split("=", 1)
                out[k.strip()] = v.strip()
    return out


def _dep_names(value: str) -> list[str]:
    """build.txt reference lists look like 'ModA, ModB@1.2.3'."""
    names = []
    for part in value.split(","):
        part = part.strip().split("@")[0].strip()
        if part:
            names.append(part)
    return names


def mod_dependencies(src: Path) -> list[str]:
    """Mods the tested mod needs at build and load time (modReferences and weakReferences)."""
    info = read_build_txt(src)
    return _dep_names(info.get("modReferences", "")) + _dep_names(info.get("weakReferences", ""))


def _dependency_search_dirs(tml: Path) -> list[Path]:
    dirs: list[Path] = []
    for p in os.environ.get("TERRARIUM_MODS_DIRS", "").split(os.pathsep):
        if p:
            dirs.append(Path(p))
    # a normal ModSources install keeps the player's own Mods folder next to it
    if REPO_DIR.parent.name == "ModSources":
        dirs.append(REPO_DIR.parent.parent / "Mods")
    dirs.append(Path.home() / "Documents" / "My Games" / "Terraria" / "tModLoader" / "Mods")
    dirs.append(Path.home() / ".local" / "share" / "Terraria" / "tModLoader" / "Mods")
    dirs.append(Path.home() / "Library" / "Application Support" / "Terraria" / "tModLoader" / "Mods")
    return dirs


def find_dependency(name: str, tml: Path) -> Path | None:
    """Locate Name.tmod in a normal tML save or in the Steam Workshop folder (newest version wins)."""
    for d in _dependency_search_dirs(tml):
        f = d / f"{name}.tmod"
        if f.exists():
            return f
    workshop = tml.parent.parent / "workshop" / "content" / TML_WORKSHOP_APP_ID
    if workshop.exists():
        found = sorted(workshop.glob(f"*/*/{name}.tmod"), key=lambda p: p.stat().st_mtime, reverse=True)
        if found:
            return found[0]
    return None
