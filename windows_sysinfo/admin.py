"""Admin privilege detection and elevation helpers."""

import ctypes
import sys
import os


def is_admin():
    """Return True if the current process has admin privileges."""
    try:
        return ctypes.windll.shell32.IsUserAnAdmin() != 0
    except Exception:
        return False


def elevate():
    """Re-launch the current process with admin rights via UAC."""
    ctypes.windll.shell32.ShellExecuteW(
        None, "runas", sys.executable, " ".join(sys.argv), None, 1
    )


def elevate_script(script_path=None):
    """Re-launch the given script with admin rights."""
    if script_path is None:
        script_path = sys.argv[0]
    args = [script_path] + sys.argv[1:]
    cmd = f'"{sys.executable}" {" ".join(args)}'
    ctypes.windll.shell32.ShellExecuteW(
        None, "runas", sys.executable, " ".join(args), None, 1
    )
