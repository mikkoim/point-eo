"""Argument parsing and exit codes of the installed command"""

import subprocess
import sys


def point_eo(*args):
    return subprocess.run(
        [sys.executable, "-m", "point_eo.cli", *args], capture_output=True, text=True
    )


def test_help_lists_commands():
    result = point_eo("--help")

    assert result.returncode == 0
    assert "sample_raster" in result.stdout


def test_missing_required_argument_fails():
    result = point_eo("predict")

    assert result.returncode == 2
    assert "--model" in result.stderr


def test_missing_command_fails():
    result = point_eo()

    assert result.returncode == 2
    assert "script" in result.stderr
