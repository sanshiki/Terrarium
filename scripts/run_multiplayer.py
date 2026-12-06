"""Run isolated Terrarium clients against a local dedicated tML server.

The server and optional observer record their own projectile observations.
All saves are copied under .terrarium.
"""
import argparse
import json
import math
import os
import shutil
import socket
import struct
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path
from Crypto.Cipher import AES

from common import REPO_DIR, find_tml_dir, save_dir, terrarium_dir, tml_command, tml_env
from run import kill_tree


from run import build_mod, prepare_dependencies
from common import ensure_window_config, restore_test_save, write_json
from project import load_project
from observations import verify
from validators import run_validators
from tcp_relay import TcpRelay

def read_client_result(path, returncode):
    if returncode != 0:
        raise RuntimeError(f"client exited unsuccessfully: {returncode}; result: {path}")
    if not path.exists():
        raise RuntimeError(f"client exited {returncode} without a scenario result: {path}")
    result = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(result, dict) or not isinstance(result.get("success"), bool):
        raise ValueError(f"invalid scenario result: {path}")
    return result


def read_checkpoint(path, name):
    result = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(result, dict) or result.get("completed") is not False or result.get("checkpoint") != name:
        raise ValueError("invalid or completed disconnect checkpoint")
    assertions = result.get("asserts")
    if (result.get("success") is not True or not isinstance(assertions, list) or not assertions
            or any(a.get("passed") is not True for a in assertions) or result.get("errors") != []):
        raise ValueError("disconnect checkpoint did not pass its preconditions")
    return result


def main():
    parser = argparse.ArgumentParser(description="Run isolated local multiplayer agent scenarios.")
    parser.add_argument("scenario")
    parser.add_argument("--mod-src", type=Path)
    parser.add_argument("--no-mod", action="store_true")
    parser.add_argument("--test-mod-src", type=Path, action="append", default=[])
    parser.add_argument("--skip-build", action="store_true")
    parser.add_argument("--trace-types", default="")
    for option in ("unique", "owners", "simultaneous", "spawns", "motion", "max-step", "final-distance"):
        parser.add_argument("--expect-" + option, action="append", default=[])
    parser.add_argument("--expect-total-min", action="append", default=[])
    parser.add_argument("--expect-damaged-npcs", type=int)
    parser.add_argument("--expect-undamaged-npcs", type=int)
    parser.add_argument("--expect-viewer-excursion", type=float)
    parser.add_argument("--observer", action="store_true")
    parser.add_argument("--observer-scenario")
    parser.add_argument("--late-observer-barrier")
    parser.add_argument("--reconnect-observer-scenario", help="after a passing observer scenario exits, reconnect Viewer with this scenario while Tester remains online")
    parser.add_argument("--reconnect-client-scenario", help="after the first client exits, reconnect the same copied character and run this scenario")
    parser.add_argument("--reconnect-delay", type=float, default=2, help="seconds to leave the first client disconnected (0..60)")
    parser.add_argument("--client-latency-ms", type=float, default=0, help="base delay per direction for the main client's TCP stream (0..1000)")
    parser.add_argument("--client-jitter-ms", type=float, default=0, help="uniform +/- delay variation, with TCP ordering preserved (0..1000)")
    parser.add_argument("--network-seed", type=int, default=1)
    parser.add_argument("--disconnect-client-at-checkpoint", help="force-close the main client's transport at this passing checkpoint, then reconnect")
    parser.add_argument("--control-trace", action="store_true")
    parser.add_argument("--sync-trace", action="store_true")
    parser.add_argument("--no-workshop", action="store_true")
    parser.add_argument("--capture-type")
    parser.add_argument("--capture-field")
    parser.add_argument("--capture-value")
    parser.add_argument("--validator", type=Path, action="append", default=[])
    parser.add_argument("--validation-config", type=Path)
    parser.add_argument("--timeout", type=int, default=180)
    args = parser.parse_args()
    if not args.mod_src and not args.no_mod:
        parser.error("give --mod-src or --no-mod")
    if args.no_mod and (args.mod_src or args.test_mod_src):
        parser.error("--no-mod cannot be combined with consumer or adapter sources")
    if args.observer_scenario and not args.observer:
        parser.error("--observer-scenario requires --observer")
    if args.capture_type and not args.observer:
        parser.error("--capture-type requires --observer")
    if args.late_observer_barrier and not args.observer_scenario:
        parser.error("--late-observer-barrier requires --observer-scenario")
    if not math.isfinite(args.reconnect_delay) or not 0 <= args.reconnect_delay <= 60:
        parser.error("--reconnect-delay must be finite and between 0 and 60 seconds")
    if args.reconnect_client_scenario and args.observer_scenario:
        parser.error("client reconnect currently requires a passive observer")
    if any(not math.isfinite(v) or not 0 <= v <= 1000 for v in (args.client_latency_ms, args.client_jitter_ms)):
        parser.error("client latency and jitter must be finite and between 0 and 1000 ms")
    if args.disconnect_client_at_checkpoint and (not args.reconnect_client_scenario or
            not all(c.isalnum() or c == "_" for c in args.disconnect_client_at_checkpoint)):
        parser.error("forced disconnect requires --reconnect-client-scenario and a simple checkpoint name")
    if args.reconnect_observer_scenario and (not args.observer_scenario or args.reconnect_client_scenario):
        parser.error("observer reconnect requires --observer-scenario and cannot combine with client reconnect")
    tml = find_tml_dir()
    run = terrarium_dir() / "multiplayer" / datetime.now().strftime("%Y%m%d-%H%M%S")
    run.mkdir(parents=True, exist_ok=True)
    restore_test_save(force=True)
    adapters, project_env = load_project(args.mod_src.resolve() if args.mod_src else None, args.test_mod_src)
    sources = [REPO_DIR] + ([args.mod_src.resolve()] if args.mod_src else []) + adapters
    names = [source.name for source in sources]
    dependencies = []
    with (run / "build.log").open("w", encoding="utf-8") as log:
        def message(value):
            print(value, file=log, flush=True)
        for source in sources[1:]:
            found = prepare_dependencies(tml, source, save_dir(), message, provided_mods=names)
            if any(name.startswith("!") for name in found):
                raise RuntimeError("Missing dependencies; see build.log")
            dependencies.extend(found)
        if not args.skip_build:
            for source in sources:
                if not build_mod(tml, source, save_dir(), message):
                    raise RuntimeError(f"Build failed for {source.name}; see {run / 'build.log'}")
    write_json(save_dir() / "Mods/enabled.json", list(dict.fromkeys(dependencies + names)))
    write_json(run / "run-manifest.json", {"scenario": args.scenario, "source_mods": [str(m) for m in sources],
                                           "test_adapters": [str(m) for m in adapters], "requested_mods": names,
                                           "reconnect_client_scenario": args.reconnect_client_scenario,
                                           "reconnect_delay_seconds": args.reconnect_delay})
    ensure_window_config(tml)
    config = json.loads(args.validation_config.read_text(encoding="utf-8")) if args.validation_config else {}
    write_json(run / "validation-config.json", config)
    server_save = run / "server"
    client_save = run / "client"
    observer_save = run / "observer"
    for save in (server_save, client_save, *([observer_save] if args.observer else [])):
        for directory in ("Mods", "Players", "Worlds"):
            (save / directory).mkdir(parents=True, exist_ok=True)
        for mod in save_dir().joinpath("Mods").glob("*.tmod"):
            shutil.copy2(mod, save / "Mods" / mod.name)
        shutil.copy2(save_dir() / "Mods" / "enabled.json", save / "Mods" / "enabled.json")
        for name in ("Tester.plr", "Tester.tplr"):
            shutil.copy2(REPO_DIR / "assets" / name, save / "Players" / name)
        for name in ("Arena.wld", "Arena.twld"):
            shutil.copy2(REPO_DIR / "assets" / name, save / "Worlds" / name)
        shutil.copy2(save_dir() / "config.json", save / "config.json")
    if args.observer:
        # Change only a copied test character; preserve the original file's length and padding.
        key = "h3y_gUyZ".encode("utf-16le")
        source = observer_save / "Players" / "Tester.plr"
        plain = AES.new(key, AES.MODE_CBC, iv=key).decrypt(source.read_bytes())
        if plain.count(b"\x06Tester") != 1:
            raise ValueError("unexpected test player format")
        plain = plain.replace(b"\x06Tester", b"\x06Viewer", 1)
        (observer_save / "Players" / "Viewer.plr").write_bytes(AES.new(key, AES.MODE_CBC, iv=key).encrypt(plain))
        shutil.copy2(REPO_DIR / "assets" / "Tester.tplr", observer_save / "Players" / "Viewer.tplr")
    (run / "frames").mkdir()

    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    env = tml_env()
    env.update(project_env)
    server_env = dict(env, TERRARIUM_TEST_SERVER="1", TERRARIUM_SERVER_TRACE=str(run / "server-projectiles.jsonl"),
                      TERRARIUM_TRACE_TYPES=args.trace_types)
    client_env = dict(env, TERRARIUM_RUN_DIR=str(run), TERRARIUM_SCENARIO=args.scenario,
                      TERRARIUM_SCENARIO_DIR=str((args.mod_src.resolve() / "TerrariumTests") if args.mod_src else (REPO_DIR / "scenarios")))
    if args.sync_trace:
        client_env["TERRARIUM_PROJECTILE_SYNC_TRACE"] = str(run / "owner-sync.jsonl")
    if args.observer_scenario:
        client_env.update(TERRARIUM_BARRIER_DIR=str(run / "barriers"), TERRARIUM_ACTOR="Tester")
        if args.control_trace:
            client_env["TERRARIUM_CONTROL_TRACE"] = str(run / "tester-controls.jsonl")
    server_args = tml_command(tml, "-server", "-nosteam", "-noupnp", "-ip", "127.0.0.1",
                              "-port", str(port), "-tmlsavedirectory", str(server_save),
                              "-world", str(server_save / "Worlds" / "Arena.wld"))
    client_args = tml_command(tml, "-nosteam", "-tmlsavedirectory", str(client_save),
                              "-join", "127.0.0.1", "-port", str(port),
                              "-player", str(client_save / "Players" / "Tester.plr"))
    observer_args = tml_command(tml, "-nosteam", "-tmlsavedirectory", str(observer_save),
                                "-join", "127.0.0.1", "-port", str(port),
                                "-player", str(observer_save / "Players" / "Viewer.plr"))
    if args.no_workshop:
        for command in (server_args, client_args, observer_args):
            command.extend(["-steamworkshopfolder", "none"])
    server = client = observer = None
    relay = None
    try:
        with (run / "server.log").open("w", encoding="utf-8") as slog, (run / "client.log").open("w", encoding="utf-8") as clog, (run / "observer.log").open("w", encoding="utf-8") as olog:
            flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
            server = subprocess.Popen(server_args, cwd=tml, env=server_env, stdin=subprocess.PIPE,
                                      stdout=slog, stderr=subprocess.STDOUT, creationflags=flags)
            deadline = time.monotonic() + args.timeout
            while time.monotonic() < deadline:
                if server.poll() is not None:
                    raise RuntimeError(f"server exited {server.returncode}")
                with socket.socket() as sock:
                    sock.settimeout(0.2)
                    if sock.connect_ex(("127.0.0.1", port)) == 0:
                        break
                time.sleep(0.5)
            else:
                raise TimeoutError("server did not listen")
            if args.client_latency_ms or args.client_jitter_ms or args.disconnect_client_at_checkpoint:
                relay = TcpRelay(port, args.client_latency_ms, args.client_jitter_ms, args.network_seed).start()
                client_args[client_args.index("-port") + 1] = str(relay.port)
            if args.late_observer_barrier:
                client = subprocess.Popen(client_args, cwd=tml, env=client_env, stdout=clog, stderr=subprocess.STDOUT)
                deadline = time.monotonic() + args.timeout
                marker = run / "barriers" / (args.late_observer_barrier + ".Tester")
                while time.monotonic() < deadline and not marker.exists():
                    if client.poll() is not None:
                        raise RuntimeError("client exited before late-observer barrier")
                    time.sleep(0.5)
                if not marker.exists():
                    raise TimeoutError("client did not reach late-observer barrier")
            if args.observer:
                observer_env = dict(env, TERRARIUM_OBSERVER_TRACE=str(run / "observer-projectiles.jsonl"),
                                    TERRARIUM_TRACE_TYPES=args.trace_types)
                if args.observer_scenario:
                    observer_env.update(TERRARIUM_RUN_DIR=str(run / "observer-test"),
                                        TERRARIUM_SCENARIO=args.observer_scenario,
                                        TERRARIUM_SCENARIO_DIR=str((args.mod_src.resolve() / "TerrariumTests") if args.mod_src else (REPO_DIR / "scenarios")),
                                        TERRARIUM_BARRIER_DIR=str(run / "barriers"), TERRARIUM_ACTOR="Viewer")
                    if args.control_trace:
                        observer_env["TERRARIUM_CONTROL_TRACE"] = str(run / "viewer-controls.jsonl")
                if args.capture_type:
                    observer_env.update(TERRARIUM_OBSERVER_CAPTURE_DIR=str(run / "observer-frames"),
                                        TERRARIUM_OBSERVER_CAPTURE_TYPE=args.capture_type,
                                        TERRARIUM_OBSERVER_CAPTURE_FIELD=args.capture_field or "",
                                        TERRARIUM_OBSERVER_CAPTURE_VALUE=args.capture_value or "")
                observer = subprocess.Popen(observer_args, cwd=tml, env=observer_env, stdout=olog, stderr=subprocess.STDOUT)
                deadline = time.monotonic() + args.timeout
                while time.monotonic() < deadline:
                    if observer.poll() is not None:
                        raise RuntimeError(f"observer exited {observer.returncode}")
                    if "Viewer has joined" in (run / "server.log").read_text(encoding="utf-8", errors="replace"):
                        break
                    time.sleep(0.5)
                else:
                    raise TimeoutError("observer did not join")
            if client is None:
                client = subprocess.Popen(client_args, cwd=tml, env=client_env, stdout=clog, stderr=subprocess.STDOUT)
            observer_result = None
            observer_reconnected_result = None
            if args.reconnect_observer_scenario:
                observer.wait(timeout=args.timeout)
                observer_result = read_client_result(run / "observer-test" / "result.json", observer.returncode)
                if not observer_result["success"]:
                    raise RuntimeError("first observer scenario failed; reconnect was not attempted")
                time.sleep(args.reconnect_delay)
                if client.poll() is not None or server.poll() is not None:
                    raise RuntimeError("client or server exited before observer reconnect")
                returned_env = dict(observer_env, TERRARIUM_RUN_DIR=str(run / "observer-reconnected"),
                                    TERRARIUM_SCENARIO=args.reconnect_observer_scenario,
                                    TERRARIUM_OBSERVER_TRACE=str(run / "reconnected-observer-projectiles.jsonl"))
                if args.control_trace:
                    returned_env["TERRARIUM_CONTROL_TRACE"] = str(run / "reconnected-viewer-controls.jsonl")
                if args.capture_type:
                    returned_env["TERRARIUM_OBSERVER_CAPTURE_DIR"] = str(run / "reconnected-observer-frames")
                write_json(run / "observer-reconnect.json", {"character": "Viewer", "mode": "scenario-exit",
                           "first_observer_exit": observer.returncode, "minimum_disconnect_seconds": args.reconnect_delay,
                           "second_scenario": args.reconnect_observer_scenario})
                with (run / "observer-reconnected.log").open("w", encoding="utf-8") as returned_log:
                    observer = subprocess.Popen(observer_args, cwd=tml, env=returned_env,
                                                stdout=returned_log, stderr=subprocess.STDOUT)
            checkpoint = None
            if args.disconnect_client_at_checkpoint:
                checkpoint_path = run / "checkpoints" / (args.disconnect_client_at_checkpoint + ".json")
                deadline = time.monotonic() + args.timeout
                while not checkpoint_path.exists() and time.monotonic() < deadline:
                    if client.poll() is not None:
                        raise RuntimeError("client exited before disconnect checkpoint")
                    time.sleep(0.1)
                if not checkpoint_path.exists():
                    raise TimeoutError("client did not reach disconnect checkpoint")
                checkpoint = read_checkpoint(checkpoint_path, args.disconnect_client_at_checkpoint)
                relay.disconnect()
                # The test owns this client process; stop it after disrupting its
                # transport, then relaunch the copied character in a fresh process.
                if client.poll() is None:
                    kill_tree(client)
                client.wait(timeout=15)
            else:
                client.wait(timeout=args.timeout)
            if args.observer_scenario:
                observer.wait(timeout=args.timeout)
            time.sleep(1)
            result = checkpoint if checkpoint is not None else read_client_result(run / "result.json", client.returncode)
            reconnect_result = None
            if args.reconnect_client_scenario:
                if not result["success"]:
                    raise RuntimeError("first client scenario failed; reconnect was not attempted")
                disconnected_at = time.monotonic()
                time.sleep(args.reconnect_delay)
                if server.poll() is not None or (observer is not None and observer.poll() is not None):
                    raise RuntimeError("server or observer exited before client reconnect")
                second_run = run / "reconnected-client"
                second_env = dict(client_env, TERRARIUM_RUN_DIR=str(second_run),
                                  TERRARIUM_SCENARIO=args.reconnect_client_scenario)
                if args.sync_trace:
                    second_env["TERRARIUM_PROJECTILE_SYNC_TRACE"] = str(run / "reconnected-sync.jsonl")
                write_json(run / "reconnect.json", {"character": "Tester", "mode": "forced-transport-close" if checkpoint is not None else "scenario-exit",
                           "first_client_exit": client.returncode,
                           "disconnected_seconds": time.monotonic() - disconnected_at,
                           "second_scenario": args.reconnect_client_scenario})
                with (run / "reconnected-client.log").open("w", encoding="utf-8") as second_log:
                    client = subprocess.Popen(client_args, cwd=tml, env=second_env,
                                              stdout=second_log, stderr=subprocess.STDOUT)
                    client.wait(timeout=args.timeout)
                reconnect_result = read_client_result(second_run / "result.json", client.returncode)
                time.sleep(1)
            if args.observer_scenario and observer_result is None:
                observer_result_path = run / "observer-test" / "result.json"
                if not observer_result_path.exists():
                    raise RuntimeError("second player exited without a scenario result")
                observer_result = json.loads(observer_result_path.read_text(encoding="utf-8"))
            if args.reconnect_observer_scenario:
                observer_reconnected_result = read_client_result(run / "observer-reconnected" / "result.json", observer.returncode)
            verification = verify(run, args, result, observer_result, observer_reconnected_result)
            if checkpoint is not None:
                verification["checks"][0] = ("client checkpoint passed before transport disruption", True, str(checkpoint_path))
                verification["first_client_completed"] = False
            if relay is not None:
                verification["network"] = dict(relay.stats)
                verification["checks"].append(("relay forwarded bytes in both directions", all(relay.stats[k] > 0 for k in
                    ("client_to_server_bytes", "server_to_client_bytes")), dict(relay.stats)))
                verification["checks"].append(("relay remained healthy", relay.error is None, str(relay.error)))
                if checkpoint is not None:
                    verification["checks"].append(("relay forced transport disconnect", relay.stats["forced_disconnects"] > 0,
                                                    relay.stats["forced_disconnects"]))
            if reconnect_result is not None:
                verification["reconnected_client_success"] = reconnect_result["success"]
                verification["checks"].append(("reconnected client scenario passed", reconnect_result["success"],
                                                str(run / "reconnected-client" / "result.json")))
            verification["checks"].extend(run_validators(run, args.validator, args.timeout))
            (run / "verification.json").write_text(json.dumps(verification, indent=2), encoding="utf-8")
            print(json.dumps(verification))
            if server.poll() is None:
                server.stdin.write(b"exit-nosave\n")
                server.stdin.flush()
                try:
                    server.wait(timeout=15)
                except subprocess.TimeoutExpired:
                    pass
            return 0 if all(check[1] for check in verification["checks"]) else 1
    finally:
        for proc in (client, observer, server):
            if proc is not None and proc.poll() is None:
                kill_tree(proc)
        if relay is not None:
            try:
                relay.close()
            finally:
                write_json(run / "network.json", relay.stats)


if __name__ == "__main__":
    sys.exit(main())
