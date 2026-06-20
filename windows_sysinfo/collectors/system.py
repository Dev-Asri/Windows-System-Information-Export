"""System information collector using platform, psutil, and WMI."""

import platform
import datetime
import os
import getpass
import subprocess
import time
import struct
import winreg
import psutil
import wmi

_STANDARD_C_FOLDERS = {
    "Program Files", "Program Files (x86)", "Windows", "Users", "ProgramData",
    "System Volume Information", "Recovery", "$Recycle.Bin", "PerfLogs",
    "$WinREAgent", "MSOCache", "Config.Msi", "Intel", "AMD", "NVIDIA", "Boot",
    "$SysReset", "Documents and Settings", "Temp",
}


class SystemCollector:
    """Collect system information: OS, user, timezone, uptime, environment."""

    def __init__(self):
        self._wmi = None

    def _get_wmi(self):
        """Lazy-initialize and return the WMI connection."""
        if self._wmi is None:
            self._wmi = wmi.WMI()
        return self._wmi

    def get_os_info(self):
        """Return operating system details via WMI and platform."""
        wmi_conn = self._get_wmi()
        result = {}
        for os_info in wmi_conn.Win32_OperatingSystem():
            result = {
                "name": os_info.Name.split("|")[0].strip(),
                "version": os_info.Version,
                "build": os_info.BuildNumber,
                "architecture": os_info.OSArchitecture,
                "install_date": str(os_info.InstallDate) if os_info.InstallDate else "",
                "last_boot": str(os_info.LastBootUpTime) if os_info.LastBootUpTime else "",
                "registered_user": os_info.RegisteredUser,
                "organization": os_info.Organization or "",
            }
            break
        result["platform"] = platform.platform()
        result["system"] = platform.system()
        result["release"] = platform.release()
        return result

    def get_user_info(self):
        """Return current user and computer name information."""
        return {
            "username": getpass.getuser(),
            "computer_name": platform.node(),
            "user_domain": os.environ.get("USERDOMAIN", ""),
            "home_drive": os.environ.get("HOMEDRIVE", ""),
            "home_path": os.environ.get("HOMEPATH", ""),
        }

    def get_timezone(self):
        """Return timezone info, UTC offset, and local/UTC times."""
        now = datetime.datetime.now()
        utc_now = datetime.datetime.utcnow()
        offset = (now - utc_now).total_seconds() / 60
        tz_name = ""
        try:
            tz_name = time.tzname[0]
        except AttributeError:
            pass
        return {
            "timezone": tz_name or str(datetime.datetime.now(datetime.timezone.utc).astimezone().tzinfo),
            "utc_offset_minutes": int(offset),
            "local_time": now.strftime("%Y-%m-%d %H:%M:%S"),
            "utc_time": utc_now.strftime("%Y-%m-%d %H:%M:%S"),
        }

    def get_environment(self):
        """Return all environment variables as a dict."""
        return dict(os.environ)

    def get_uptime(self):
        """Return system uptime in days, hours, minutes."""
        try:
            boot_time = psutil.boot_time()
            uptime_seconds = time.time() - boot_time
            days = int(uptime_seconds // 86400)
            hours = int((uptime_seconds % 86400) // 3600)
            minutes = int((uptime_seconds % 3600) // 60)
            return {"days": days, "hours": hours, "minutes": minutes, "total_seconds": int(uptime_seconds)}
        except Exception:
            return {}

    def get_activation_info(self):
        """Return Windows activation status from SoftwareLicensingProduct."""
        result = {"license_status": "", "product_key_channel": "", "partial_product_key": "", "kms_host": "", "kms_port": ""}
        try:
            key = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,
                                 r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\SoftwareProtectionPlatform")
            try:
                result["kms_host"] = winreg.QueryValueEx(key, "KeyManagementServiceName")[0]
            except FileNotFoundError:
                pass
            try:
                result["kms_port"] = str(winreg.QueryValueEx(key, "KeyManagementServicePort")[0])
            except FileNotFoundError:
                pass
            winreg.CloseKey(key)
        except Exception:
            pass
        try:
            proc = subprocess.run(
                ["powershell", "-NoProfile", "-Command",
                 "try { $p = Get-CimInstance SoftwareLicensingProduct -Filter \"Description like 'Windows%' AND PartialProductKey is not null\" -ErrorAction Stop; if ($p) { Write-Output \"$($p.LicenseStatus)|$($p.ProductKeyChannel)|$($p.PartialProductKey)\" } else { Write-Output '-1||' } } catch { Write-Output '-1||' }"],
                capture_output=True, text=True, timeout=10)
            out = proc.stdout.strip()
            if out:
                parts = out.split("|")
                if len(parts) == 3 and parts[0] != "-1":
                    status_map = {"0": "Unlicensed", "1": "Licensed", "2": "Out-Of-Box-Grace",
                                  "3": "Out-Of-Tolerance-Grace", "4": "Non-Genuine-Grace",
                                  "5": "Notification", "6": "Extended-Grace"}
                    result["license_status"] = status_map.get(parts[0], parts[0])
                    result["product_key_channel"] = parts[1]
                    result["partial_product_key"] = parts[2]
        except Exception:
            pass
        if not result["license_status"] and result["kms_host"]:
            result["license_status"] = "KMS-Activated"
        return result

    def get_license_info(self):
        """Return Windows license/product key information from registry."""
        result = {"product_id": "", "product_key": "", "registered_owner": "", "registered_organization": ""}
        try:
            key = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,
                                 r"SOFTWARE\Microsoft\Windows NT\CurrentVersion")
            result["product_id"] = winreg.QueryValueEx(key, "ProductId")[0]
            result["registered_owner"] = winreg.QueryValueEx(key, "RegisteredOwner")[0]
            result["registered_organization"] = winreg.QueryValueEx(key, "RegisteredOrganization")[0]
            digital_id = winreg.QueryValueEx(key, "DigitalProductId")[0]
            winreg.CloseKey(key)

            raw = bytes(digital_id[52:52 + 15])
            key_chars = "BCDFGHJKMPQRTVWXY2346789"
            key_str = []
            for i in range(24, -1, -1):
                c = 0
                for j in range(14, -1, -1):
                    c = (c << 8) | raw[j]
                    raw = raw[:j] + bytes([c // 24]) + raw[j + 1:]
                    c %= 24
                key_str.insert(0, key_chars[c])
            key_str.insert(5, "-")
            key_str.insert(11, "-")
            key_str.insert(17, "-")
            key_str.insert(23, "-")
            result["product_key"] = "".join(key_str)
        except Exception:
            try:
                winreg.CloseKey(key)
            except Exception:
                pass
        return result

    def get_c_drive_folders(self, include_files=False):
        """Scan C: drive non-standard items. If include_files is False, only directories."""
        entries = []
        try:
            for entry in os.scandir("C:\\"):
                if entry.name in _STANDARD_C_FOLDERS or entry.name.startswith("$") or entry.name.startswith("."):
                    continue
                self._scan_entry(entries, entry, include_files)
        except Exception:
            pass
        return entries

    def _scan_entry(self, entries, entry, include_files):
        """Recursively add entry info. Only recurse into dirs; add files only if include_files."""
        try:
            st = entry.stat()
            mtime = datetime.datetime.fromtimestamp(st.st_mtime).strftime("%Y-%m-%d %H:%M")
            is_dir = entry.is_dir(follow_symlinks=False)
            if not include_files and not is_dir:
                return
            size = st.st_size
            size_str = f"{size:,}" if not is_dir else ""
            entries.append({
                "name": entry.name,
                "path": entry.path,
                "type": "DIR" if is_dir else "FILE",
                "size": size_str,
                "date": mtime,
            })
            if is_dir:
                for child in os.scandir(entry.path):
                    self._scan_entry(entries, child, include_files)
        except Exception:
            pass

    @staticmethod
    def save_c_drive_list(entries, output_path):
        """Save C: drive list to a DIR-style text file."""
        try:
            with open(output_path, "w", encoding="utf-8") as f:
                f.write(f"{'Type':4} {'Date':16} {'Size':12}  Path\n")
                f.write(f"{'----':4} {'----':16} {'----':12}  ----\n")
                for item in entries:
                    t = item["type"]
                    d = item["date"]
                    s = item["size"]
                    if s:
                        s = s.rjust(12)
                    else:
                        s = " " * 12
                    f.write(f"{t:4} {d} {s} {item['path']}\n")
        except Exception:
            pass

    def get_drivers(self):
        """Return list of installed drivers via WMI Win32_PnPSignedDriver."""
        drivers = []
        try:
            wmi_conn = self._get_wmi()
            for d in wmi_conn.Win32_PnPSignedDriver():
                try:
                    nm = getattr(d, "DeviceName", "") or ""
                    if not nm:
                        continue
                    ddate = ""
                    try:
                        raw = d.DriverDate or ""
                        if len(raw) >= 8:
                            ddate = f"{raw[:4]}-{raw[4:6]}-{raw[6:8]}"
                    except Exception:
                        pass
                    drivers.append({
                        "name": nm,
                        "provider": getattr(d, "DriverProviderName", "") or "",
                        "version": getattr(d, "DriverVersion", "") or "",
                        "date": ddate,
                        "hardware_id": (getattr(d, "HardwareID", None) or [""])[0] if hasattr(d, "HardwareID") else "",
                    })
                except Exception:
                    pass
        except Exception:
            pass
        drivers.sort(key=lambda x: x["name"].lower())
        return drivers

    @staticmethod
    def save_drivers_list(entries, output_path):
        """Save driver list to a formatted text file."""
        try:
            with open(output_path, "w", encoding="utf-8") as f:
                f.write(f"{'Driver Name':50} {'Provider':30} {'Version':20} {'Date':12}  Hardware ID\n")
                f.write(f"{'='*50} {'='*30} {'='*20} {'='*12}  {'='*40}\n")
                for item in entries:
                    nm = item["name"][:50] if len(item["name"]) > 50 else item["name"]
                    pr = item["provider"][:30]
                    vr = item["version"][:20]
                    dt = item["date"]
                    hw = item["hardware_id"]
                    f.write(f"{nm:50} {pr:30} {vr:20} {dt:12}  {hw}\n")
        except Exception:
            pass

    def get_users(self):
        """Return list of local user accounts with status and group info."""
        wmi_conn = self._get_wmi()
        users = []
        try:
            local_domain = platform.node()
            for account in wmi_conn.Win32_UserAccount(Domain=local_domain):
                groups = []
                try:
                    for group in account.associators(wmi_association_class="Win32_GroupUser"):
                        groups.append(group.Name)
                except Exception:
                    pass
                status = "Disabled" if account.Disabled else ("Locked" if account.Lockout else "Active")
                acct_type = "Administrator" if account.SIDType == 1 else "User"
                users.append({
                    "name": account.Name,
                    "full_name": account.FullName or "-",
                    "status": status,
                    "type": acct_type,
                    "sid": account.SID,
                    "groups": ", ".join(sorted(groups)) if groups else "-",
                })
        except Exception:
            pass
        return sorted(users, key=lambda u: u["name"])

    def collect(self):
        """Collect all system data and return as a dict."""
        return {
            "os": self.get_os_info(),
            "user": self.get_user_info(),
            "timezone": self.get_timezone(),
            "uptime": self.get_uptime(),
            "environment": self.get_environment(),
            "license": self.get_license_info(),
            "activation": self.get_activation_info(),
            "users": self.get_users(),
        }
