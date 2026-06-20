"""Windows System Information Export - package initializer."""

from .main import main
from .admin import is_admin, elevate, elevate_script
from .gui import SysInfoGUI


def entry_point():
    import sys
    sys.exit(main() or 0)


__all__ = ["entry_point", "is_admin", "elevate", "elevate_script", "SysInfoGUI", "main"]
