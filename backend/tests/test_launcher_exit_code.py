"""Tests for launcher exit-code propagation when child processes crash."""

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def _load_launcher():
    spec = importlib.util.spec_from_file_location("rb_launcher", ROOT / "scripts" / "launcher.py")
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_child_failure_exit_code_propagates_crash_codes():
    launcher = _load_launcher()
    assert launcher.child_failure_exit_code([3]) == 3
    assert launcher.child_failure_exit_code([1]) == 1
    assert launcher.child_failure_exit_code([0, 3]) == 3
    assert launcher.child_failure_exit_code([-9]) == 1
    assert launcher.child_failure_exit_code([999]) == 1


def test_child_failure_exit_code_keeps_normal_and_interrupt_zero():
    launcher = _load_launcher()
    assert launcher.child_failure_exit_code([0]) == 0
    assert launcher.child_failure_exit_code([None]) == 0
    assert launcher.child_failure_exit_code([-2]) == 0
    assert launcher.child_failure_exit_code([3221225786]) == 0
    assert launcher.child_failure_exit_code([3], interrupted=True) == 0
