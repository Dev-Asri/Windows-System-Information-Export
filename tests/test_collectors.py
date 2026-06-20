import unittest
from windows_sysinfo.collectors.network import NetworkCollector
from windows_sysinfo.collectors.hardware import HardwareCollector
from windows_sysinfo.collectors.software import SoftwareCollector
from windows_sysinfo.collectors.system import SystemCollector


class TestNetworkCollector(unittest.TestCase):
    def setUp(self):
        self.collector = NetworkCollector()

    def test_hostname(self):
        hostname = self.collector.get_hostname()
        self.assertIsInstance(hostname, str)
        self.assertTrue(len(hostname) > 0)

    def test_interfaces(self):
        interfaces = self.collector.get_interfaces()
        self.assertIsInstance(interfaces, list)

    def test_io_counters(self):
        counters = self.collector.get_io_counters()
        self.assertIsInstance(counters, dict)

    def test_collect(self):
        data = self.collector.collect()
        self.assertIn("hostname", data)
        self.assertIn("interfaces", data)
        self.assertIn("io_counters", data)


class TestHardwareCollector(unittest.TestCase):
    def setUp(self):
        self.collector = HardwareCollector()

    def test_cpu(self):
        cpu = self.collector.get_cpu()
        self.assertIn("name", cpu)
        self.assertIn("cores", cpu)

    def test_memory(self):
        mem = self.collector.get_memory()
        self.assertIn("total_gb", mem)
        self.assertIn("percent", mem)

    def test_disks(self):
        disks = self.collector.get_disks()
        self.assertIsInstance(disks, list)

    def test_collect(self):
        data = self.collector.collect()
        self.assertIn("cpu", data)
        self.assertIn("memory", data)
        self.assertIn("disks", data)


class TestSoftwareCollector(unittest.TestCase):
    def setUp(self):
        self.collector = SoftwareCollector()

    def test_reg_installed_programs(self):
        programs = self.collector.get_reg_installed_programs()
        self.assertIsInstance(programs, list)

    def test_collect(self):
        data = self.collector.collect()
        self.assertIn("registry_installed_programs", data)


class TestSystemCollector(unittest.TestCase):
    def setUp(self):
        self.collector = SystemCollector()

    def test_os_info(self):
        info = self.collector.get_os_info()
        self.assertIn("name", info)
        self.assertIn("version", info)

    def test_user_info(self):
        info = self.collector.get_user_info()
        self.assertIn("username", info)
        self.assertIn("computer_name", info)

    def test_timezone(self):
        tz = self.collector.get_timezone()
        self.assertIn("local_time", tz)
        self.assertIn("utc_offset_minutes", tz)

    def test_uptime(self):
        uptime = self.collector.get_uptime()
        self.assertIn("days", uptime)

    def test_license(self):
        lic = self.collector.get_license_info()
        self.assertIn("product_id", lic)
        self.assertIn("product_key", lic)

    def test_activation(self):
        act = self.collector.get_activation_info()
        self.assertIn("license_status", act)
        self.assertIn("partial_product_key", act)

    def test_collect(self):
        data = self.collector.collect()
        self.assertIn("os", data)
        self.assertIn("user", data)
        self.assertIn("timezone", data)
        self.assertIn("license", data)
        self.assertIn("activation", data)


if __name__ == "__main__":
    unittest.main()
