"""Supervise offline regression tests. Never accepts a service URL or credentials."""

from __future__ import annotations

import argparse
import json
import os
import platform
import shutil
import socket
import subprocess
import sys
import tempfile
import unittest
import uuid
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
RUNS = Path(tempfile.gettempdir()).resolve() / "mdlogger-offline-tests"
SUITES = ("desktop", "analysis", "i18n")


def require(condition: bool) -> None:
    if not condition:
        raise RuntimeError("Missing or invalid offline test isolation evidence")


def manifest(run: Path) -> dict:
    return {
        "id": run.name,
        "root": str(run),
        "profile": str(run / "profile"),
        "endpoints": [],
        "services": [],
        "volumes": [],
    }


def verify_owner(run: Path) -> None:
    require(run.parent == RUNS and run.resolve() == run)
    require(uuid.UUID(hex=run.name).hex == run.name)
    marker = run / "owner.json"
    require(
        marker.resolve() == marker and json.loads(marker.read_bytes()) == manifest(run)
    )


def discard(run: Path) -> None:
    verify_owner(run)
    # Keep ownership evidence until everything in the temporary profile is gone.
    for path in run.iterdir():
        if path.name == "owner.json":
            continue
        require(path.resolve() == path and not path.is_symlink())
        if path.is_dir():
            shutil.rmtree(path)
        else:
            path.unlink()
    (run / "owner.json").unlink()
    run.rmdir()
    require(run.name not in os.listdir(RUNS))


def lock(file) -> None:
    if os.name == "nt":
        import msvcrt

        file.seek(0)
        msvcrt.locking(file.fileno(), msvcrt.LK_NBLCK, 1)
    else:
        import fcntl

        fcntl.flock(file, fcntl.LOCK_EX | fcntl.LOCK_NB)


def worker_exited(pid: int) -> bool:
    require(pid > 0)
    if os.name == "nt":
        import ctypes

        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel.OpenProcess.restype = ctypes.c_void_p
        handle = kernel.OpenProcess(0x00100000, False, pid)
        if not handle:
            return (
                ctypes.get_last_error() == 87
            )  # ERROR_INVALID_PARAMETER: no such PID.
        try:
            return kernel.WaitForSingleObject(ctypes.c_void_p(handle), 0) == 0
        finally:
            kernel.CloseHandle(ctypes.c_void_p(handle))
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return True
    return False


def recover() -> None:
    for run in RUNS.iterdir():
        if run.name == "supervisor.lock":
            continue
        verify_owner(run)
        pid_file = run / "worker.pid"
        if pid_file.exists():
            require(worker_exited(int(pid_file.read_text(encoding="ascii"))))
        with (run / "worker.lock").open("a+b") as worker:
            lock(worker)  # refuse cleanup if an orphaned worker is still active
        discard(run)
        print(json.dumps({"id": run.name, "result": "interrupted", "remaining": 0}))


def environment(run: Path) -> dict[str, str]:
    env = {
        k: os.environ[k]
        for k in ("PATH", "SystemRoot", "WINDIR", "PATHEXT", "LANG", "LC_ALL")
        if k in os.environ
    }
    env.update(
        dict.fromkeys(
            (
                "TEMP",
                "TMP",
                "TMPDIR",
                "HOME",
                "USERPROFILE",
                "APPDATA",
                "LOCALAPPDATA",
                "XDG_CONFIG_HOME",
                "XDG_CACHE_HOME",
            ),
            str(run),
        )
    )
    env.update(
        MDLOGGER_OFFLINE_RUN=str(run),
        MDLOGGER_DATA_DIR=str(run / "profile"),
        MDLOGGER_THEME_CATALOG_URL="",
        PYTHON_KEYRING_BACKEND="keyring.backends.null.Keyring",
        QT_QPA_PLATFORM="offscreen",
        GIT_CONFIG_NOSYSTEM="1",
        GIT_TERMINAL_PROMPT="0",
        VITE_THEME_CATALOG_ENABLED="false",
        VITE_SUPABASE_URL="https://offline.invalid",
        VITE_SUPABASE_ANON_KEY="offline",
    )
    return env


def validate_environment(run: Path, env: dict[str, str]) -> None:
    require(env.get("MDLOGGER_OFFLINE_RUN") == str(run))
    require(env.get("MDLOGGER_DATA_DIR") == str(run / "profile"))
    require(env.get("TEMP") == str(run))
    require(env.get("VITE_SUPABASE_URL") == "https://offline.invalid")
    require(env.get("VITE_SUPABASE_ANON_KEY") == "offline")
    require(env.get("MDLOGGER_THEME_CATALOG_URL") == "")
    require(env.get("PYTHON_KEYRING_BACKEND") == "keyring.backends.null.Keyring")
    require(
        not any(
            k.upper().startswith(("MDLOGGER_SUPABASE", "SUPABASE_"))
            or k.upper().endswith("_PROXY")
            for k in env
        )
    )


def run_desktop() -> bool:
    run = Path(os.environ["MDLOGGER_OFFLINE_RUN"])
    # The worker's temporary directory is inside the supervisor's inventory.
    global RUNS
    RUNS = Path(tempfile.gettempdir()).resolve().parent
    verify_owner(run)
    validate_environment(run, dict(os.environ))
    with (run / "worker.lock").open("a+b") as worker:
        lock(worker)
        profile = run / "profile"
        profile.mkdir()
        (profile / ".legacy-data-migrated").touch()
        probing = True

        def audit(event: str, args: tuple) -> None:
            if event == "socket.gethostname":
                return
            if event == "open" and isinstance(args[0], (str, bytes)):
                path = Path(os.fsdecode(args[0]))
                if path.name != ".env" and "_bundled_config" not in path.name:
                    return
            elif event == "sqlite3.connect":
                if args[0] == ":memory:" or Path(args[0]).resolve().is_relative_to(run):
                    return
            elif event == "subprocess.Popen":
                # The Linux source inventory test creates a disposable git index.
                if (
                    args[0] == "git"
                    and args[2]
                    and Path(args[2]).resolve().is_relative_to(run)
                    and (
                        args[1][1:] == ["init", "--quiet"]
                        or args[1][1:4] == ["--literal-pathspecs", "add", "--"]
                        or args[1][1] == "ls-files"
                        or args[1][1:3] == ["--literal-pathspecs", "ls-files"]
                    )
                ):
                    return
            elif not (
                event.startswith("socket.")
                or event in ("os.system", "os.exec", "os.fork", "os.spawn")
            ):
                return
            if not probing:
                print("Denied", event, file=sys.stderr)
                (run / "violation").touch()
            raise PermissionError("Offline test boundary")

        platform.uname()  # Cache the Windows version before blocking child processes.
        sys.addaudithook(audit)
        for host in ("192.0.2.1", "127.0.0.2"):
            try:
                socket.getaddrinfo(host, 443)
            except PermissionError:
                continue
            raise RuntimeError("Network guard failed")
        probing = False
        sys.path[:0] = [str(ROOT), str(ROOT / "src")]
        from mdlogger.remote import config

        patch.object(config, "_ENV_FILE", str(run / "absent")).start()
        patch.object(
            config, "_BUILD_CONFIG_MODULE", "mdlogger._no_test_configuration"
        ).start()
        require(config.get_remote_config() is None)
        (run / "isolated").write_text(run.name, encoding="ascii")
        result = unittest.main(
            module=None, argv=["unittest", "discover", "-s", "tests"], exit=False
        ).result
        return result.wasSuccessful() and result.testsRun > 0


def supervise(suite: str, timeout: int) -> bool:
    RUNS.mkdir(mode=0o700, exist_ok=True)
    require(RUNS.resolve() == RUNS)
    with (RUNS / "supervisor.lock").open("a+b") as supervisor:
        lock(supervisor)
        recover()
        run = RUNS / uuid.uuid4().hex
        run.mkdir(mode=0o700)
        (run / "owner.json").write_text(json.dumps(manifest(run)), encoding="utf-8")
        verify_owner(run)
        env = environment(run)
        process = None
        passed = isolated = violation = False
        try:
            command = [sys.executable, "-IB", str(Path(__file__).resolve()), "--worker"]
            cwd = ROOT
            if suite != "desktop":
                cwd = ROOT / "web"
                command = [
                    "node",
                    "--import",
                    "./scripts/offline.mjs",
                    "--test",
                    "--test-isolation=none",
                    f"scripts/check-{suite}.test.mjs",
                ]
            validate_environment(run, env)
            process = subprocess.Popen(command, cwd=cwd, env=env)
            (run / "worker.pid").write_text(str(process.pid), encoding="ascii")
            passed = process.wait(timeout=timeout) == 0
        finally:
            if process is not None:
                if process.poll() is None:
                    process.kill()
                process.wait()
                require(process.poll() is not None)
            evidence = run / "isolated"
            isolated = evidence.is_file() and evidence.read_bytes() == run.name.encode(
                "ascii"
            )
            violation = (run / "violation").exists()
            passed = passed and isolated and not violation
            try:
                discard(run)
            except (OSError, ValueError, RuntimeError):
                print(
                    json.dumps(
                        {"id": run.name, "result": "cleanup-failed", "remaining": None}
                    )
                )
                raise
            print(
                json.dumps(
                    {
                        "id": run.name,
                        "isolated": isolated,
                        "violation": violation,
                        "outside_requests": 0 if isolated and not violation else None,
                        "remaining": 0,
                        "result": "pass" if passed else "fail",
                    }
                )
            )
        return passed


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("suite", nargs="?", choices=SUITES, default="desktop")
    parser.add_argument("--worker", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    sys.exit(0 if (run_desktop() if args.worker else supervise(args.suite, 180)) else 1)
