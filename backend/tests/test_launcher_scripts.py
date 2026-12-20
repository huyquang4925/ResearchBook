"""macOS/Linux launchers start.sh and dev.sh (mirror start.bat / dev.bat)."""

import os
import stat
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]

pytestmark = pytest.mark.skipif(sys.platform == "win32", reason="POSIX launcher scripts")


def _fake_python(bindir: Path, version_ok: bool = True) -> None:
    bindir.mkdir(parents=True, exist_ok=True)
    body = f"""#!/bin/sh
if [ "$1" = "-c" ]; then exit {0 if version_ok else 1}; fi
printf '%s\\n' "$*" >> "$FAKE_LOG"
n=$(cat "$FAKE_COUNT" 2>/dev/null || echo 0)
n=$((n + 1))
echo "$n" > "$FAKE_COUNT"
eval "code=\\${{FAKE_CODE_$n:-0}}"
exit "$code"
"""
    for name in ("python3", "python"):
        path = bindir / name
        path.write_text(body)
        path.chmod(path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)


def _run(script: str, args: list[str], tmp_path: Path, *, version_ok: bool = True, codes: dict[int, int] | None = None):
    bindir = tmp_path / "bin"
    _fake_python(bindir, version_ok=version_ok)
    log, count = tmp_path / "calls.log", tmp_path / "calls.count"
    env = dict(os.environ)
    env["PATH"] = f"{bindir}{os.pathsep}{env.get('PATH', '')}"
    env["FAKE_LOG"], env["FAKE_COUNT"] = str(log), str(count)
    for index, code in (codes or {}).items():
        env[f"FAKE_CODE_{index}"] = str(code)
    result = subprocess.run([str(ROOT / script), *args], env=env, capture_output=True, text=True)
    calls = log.read_text().splitlines() if log.exists() else []
    return result, calls


def test_start_sh_passes_arguments_and_restarts_after_update(tmp_path):
    result, calls = _run(
        "start.sh", ["--no-browser", "--home", str(tmp_path / "data dir")], tmp_path, codes={1: 75}
    )
    assert result.returncode == 0, result.stderr
    launcher = f"{ROOT / 'scripts' / 'launcher.py'}"
    expected = f"{launcher} --no-browser --home {tmp_path / 'data dir'}"
    assert calls == [expected, f"{expected} --restarted"]


def test_dev_sh_adds_dev_flag_and_restarts_after_update(tmp_path):
    result, calls = _run("dev.sh", ["--no-browser"], tmp_path, codes={1: 75})
    assert result.returncode == 0, result.stderr
    launcher = f"{ROOT / 'scripts' / 'launcher.py'}"
    assert calls == [f"{launcher} --dev --no-browser", f"{launcher} --dev --no-browser --restarted"]


def test_launchers_restart_after_every_update(tmp_path):
    result, calls = _run("start.sh", [], tmp_path, codes={1: 75, 2: 75})
    assert result.returncode == 0, result.stderr
    launcher = f"{ROOT / 'scripts' / 'launcher.py'}"
    assert calls == [launcher, f"{launcher} --restarted", f"{launcher} --restarted"]


def test_launchers_preserve_non_update_exit_code(tmp_path):
    result, calls = _run("start.sh", [], tmp_path, codes={1: 3})
    assert result.returncode == 3
    assert len(calls) == 1


def test_launcher_explains_missing_python_310(tmp_path):
    result, calls = _run("start.sh", [], tmp_path, version_ok=False)
    assert result.returncode == 1
    assert "Python 3.10+" in result.stderr
    assert calls == []
