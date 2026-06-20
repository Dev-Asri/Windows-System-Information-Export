"""Network information collector using psutil and WMI."""

import socket
import psutil
import wmi


class NetworkCollector:
    """Collect network information: hostname, interfaces, IO counters, connections."""

    def __init__(self):
        self._wmi = None

    def _get_wmi(self):
        """Lazy-initialize and return the WMI connection."""
        if self._wmi is None:
            self._wmi = wmi.WMI()
        return self._wmi

    def get_hostname(self):
        """Return the system hostname via socket."""
        return socket.gethostname()

    def get_interfaces(self):
        """Return list of network interfaces with addresses."""
        wmi_conn = self._get_wmi()
        wmi_names = {}
        try:
            for adapter in wmi_conn.Win32_NetworkAdapter():
                if adapter.NetConnectionID:
                    wmi_names[adapter.NetConnectionID] = adapter.Name.strip()
        except Exception:
            pass

        interfaces = []
        for iface in psutil.net_if_addrs().items():
            name, addrs = iface
            entry = {
                "name": name,
                "description": wmi_names.get(name, ""),
                "addresses": []
            }
            for addr in addrs:
                entry["addresses"].append({
                    "family": str(addr.family),
                    "address": addr.address,
                    "netmask": addr.netmask,
                    "broadcast": addr.broadcast,
                })
            interfaces.append(entry)
        return interfaces

    def get_io_counters(self):
        """Return network IO statistics per interface."""
        counters = psutil.net_io_counters(pernic=True)
        result = {}
        for name, stats in counters.items():
            result[name] = {
                "bytes_sent": stats.bytes_sent,
                "bytes_recv": stats.bytes_recv,
                "packets_sent": stats.packets_sent,
                "packets_recv": stats.packets_recv,
                "errin": stats.errin,
                "errout": stats.errout,
                "dropin": stats.dropin,
                "dropout": stats.dropout,
            }
        return result

    def get_connections(self):
        """Return list of current network connections."""
        connections = []
        for conn in psutil.net_connections():
            laddr = f"{conn.laddr.ip}:{conn.laddr.port}" if conn.laddr else ""
            raddr = f"{conn.raddr.ip}:{conn.raddr.port}" if conn.raddr else ""
            connections.append({
                "fd": conn.fd,
                "family": str(conn.family),
                "type": str(conn.type),
                "local_address": laddr,
                "remote_address": raddr,
                "status": conn.status,
                "pid": conn.pid,
            })
        return connections

    def collect(self):
        """Collect all network data and return as a dict."""
        return {
            "hostname": self.get_hostname(),
            "interfaces": self.get_interfaces(),
            "io_counters": self.get_io_counters(),
            "connections": self.get_connections(),
        }
