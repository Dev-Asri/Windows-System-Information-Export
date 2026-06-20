"""Hardware information collector using psutil and WMI."""

import psutil
import wmi


class HardwareCollector:
    """Collect hardware information: CPU, memory, disks, GPU, motherboard."""

    def __init__(self):
        self._wmi = None

    def _get_wmi(self):
        """Lazy-initialize and return the WMI connection."""
        if self._wmi is None:
            self._wmi = wmi.WMI()
        return self._wmi

    def get_cpu(self):
        """Return CPU information including usage and load."""
        wmi_conn = self._get_wmi()
        result = {}
        for cpu in wmi_conn.Win32_Processor():
            result = {
                "name": cpu.Name.strip(),
                "cores": cpu.NumberOfCores,
                "logical_processors": cpu.NumberOfLogicalProcessors,
                "max_clock_speed_mhz": cpu.MaxClockSpeed,
                "architecture": cpu.Architecture,
                "manufacturer": cpu.Manufacturer,
            }
            break
        result["usage_percent"] = psutil.cpu_percent(interval=0.5)
        result["load_avg"] = ", ".join(str(x) for x in psutil.getloadavg())
        return result

    def get_memory(self):
        """Return virtual and swap memory information."""
        mem = psutil.virtual_memory()
        swap = psutil.swap_memory()
        return {
            "total_gb": round(mem.total / (1024 ** 3), 2),
            "available_gb": round(mem.available / (1024 ** 3), 2),
            "used_gb": round(mem.used / (1024 ** 3), 2),
            "percent": mem.percent,
            "swap_total_gb": round(swap.total / (1024 ** 3), 2),
            "swap_used_gb": round(swap.used / (1024 ** 3), 2),
            "swap_percent": swap.percent,
        }

    def get_disks(self):
        """Return list of disk partitions with usage info."""
        disks = []
        for disk in psutil.disk_partitions():
            usage = psutil.disk_usage(disk.mountpoint)
            disks.append({
                "device": disk.device,
                "mountpoint": disk.mountpoint,
                "fstype": disk.fstype,
                "total_gb": round(usage.total / (1024 ** 3), 2),
                "used_gb": round(usage.used / (1024 ** 3), 2),
                "free_gb": round(usage.free / (1024 ** 3), 2),
                "percent": usage.percent,
            })
        return disks

    def get_gpu(self):
        """Return list of GPU controllers via WMI."""
        wmi_conn = self._get_wmi()
        gpus = []
        for gpu in wmi_conn.Win32_VideoController():
            gpus.append({
                "name": gpu.Name.strip(),
                "adapter_ram_gb": round(gpu.AdapterRAM / (1024 ** 3), 2) if gpu.AdapterRAM else 0,
                "driver_version": gpu.DriverVersion,
                "resolution": f"{gpu.CurrentHorizontalResolution}x{gpu.CurrentVerticalResolution}" if gpu.CurrentHorizontalResolution else "",
            })
        return gpus

    def get_motherboard(self):
        """Return motherboard/baseboard information via WMI."""
        wmi_conn = self._get_wmi()
        result = {}
        for board in wmi_conn.Win32_BaseBoard():
            result = {
                "manufacturer": board.Manufacturer,
                "product": board.Product,
                "serial": board.SerialNumber,
                "version": board.Version,
            }
            break
        return result

    def collect(self):
        """Collect all hardware data and return as a dict."""
        return {
            "cpu": self.get_cpu(),
            "memory": self.get_memory(),
            "disks": self.get_disks(),
            "gpu": self.get_gpu(),
            "motherboard": self.get_motherboard(),
        }
