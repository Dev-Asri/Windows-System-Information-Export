"""Software information collector using WMI and Windows Registry."""

import wmi
import winreg


class SoftwareCollector:
    """Collect software information: installed programs, startup, features."""

    def __init__(self):
        self._wmi = None

    def _get_wmi(self):
        """Lazy-initialize and return the WMI connection."""
        if self._wmi is None:
            self._wmi = wmi.WMI()
        return self._wmi

    def get_installed_programs(self):
        """Return list of installed programs via WMI (currently disabled)."""
        return []

    def get_startup_programs(self):
        """Return list of startup programs via WMI."""
        wmi_conn = self._get_wmi()
        startups = []
        try:
            for product in wmi_conn.Win32_StartupCommand():
                startups.append({
                    "name": product.Name,
                    "command": product.Command,
                    "location": product.Location,
                    "user": product.User,
                })
        except Exception:
            pass
        return startups

    def get_windows_features(self):
        """Return list of Windows optional features and their install state."""
        wmi_conn = self._get_wmi()
        features = []
        try:
            for feature in wmi_conn.Win32_OptionalFeature():
                features.append({
                    "name": feature.Name,
                    "installed": feature.InstallState == 1,
                })
        except Exception:
            pass
        return features

    def _get_reg_installed(self, hive, subkey):
        """Return installed programs from a given registry hive and subkey."""
        programs = []
        try:
            with winreg.OpenKey(hive, subkey) as key:
                i = 0
                while True:
                    try:
                        name = winreg.EnumKey(key, i)
                        with winreg.OpenKey(key, name) as sub:
                            display_name = ""
                            version = ""
                            publisher = ""
                            try:
                                display_name = winreg.QueryValueEx(sub, "DisplayName")[0]
                            except FileNotFoundError:
                                pass
                            try:
                                version = winreg.QueryValueEx(sub, "DisplayVersion")[0]
                            except FileNotFoundError:
                                pass
                            try:
                                publisher = winreg.QueryValueEx(sub, "Publisher")[0]
                            except FileNotFoundError:
                                pass
                            try:
                                install_path = winreg.QueryValueEx(sub, "InstallLocation")[0]
                            except FileNotFoundError:
                                install_path = ""
                            if display_name:
                                programs.append({
                                    "name": display_name,
                                    "version": version,
                                    "publisher": publisher,
                                    "install_path": install_path,
                                })
                        i += 1
                    except OSError:
                        break
        except FileNotFoundError:
            pass
        return programs

    def get_reg_installed_programs(self):
        """Return installed programs from all registry Uninstall keys."""
        paths = [
            (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"),
            (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall"),
            (winreg.HKEY_CURRENT_USER, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"),
        ]
        programs = []
        for hive, path in paths:
            programs.extend(self._get_reg_installed(hive, path))
        return programs

    def collect(self):
        """Collect all software data and return as a dict."""
        return {
            "wmi_installed_programs": self.get_installed_programs(),
            "registry_installed_programs": self.get_reg_installed_programs(),
            "startup_programs": self.get_startup_programs(),
            "windows_features": self.get_windows_features(),
        }
