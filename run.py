"""Entry point for Windows System Information Export."""
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from windows_sysinfo import entry_point

if __name__ == "__main__":
    sys.exit(entry_point() or 0)
