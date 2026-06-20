import unittest
import tempfile
import os
from windows_sysinfo.reporters.json_reporter import JSONReporter
from windows_sysinfo.reporters.html_reporter import HTMLReporter
from windows_sysinfo.reporters.text_reporter import TextReporter


SAMPLE_DATA = {
    "system": {
        "os": {"name": "Windows 11 Pro", "version": "10.0.22631"},
        "user": {"username": "testuser", "computer_name": "DESKTOP-TEST"},
    }
}


class TestJSONReporter(unittest.TestCase):
    def setUp(self):
        self.reporter = JSONReporter()

    def test_generate_string(self):
        output = self.reporter.generate(SAMPLE_DATA)
        self.assertIsInstance(output, str)
        self.assertIn("Windows 11 Pro", output)

    def test_generate_file(self):
        with tempfile.NamedTemporaryFile(suffix=".json", delete=False) as f:
            path = f.name
        try:
            self.reporter.generate(SAMPLE_DATA, output_path=path)
            with open(path, "r", encoding="utf-8") as f:
                content = f.read()
            self.assertIn("Windows 11 Pro", content)
        finally:
            os.unlink(path)


class TestHTMLReporter(unittest.TestCase):
    def setUp(self):
        self.reporter = HTMLReporter()

    def test_generate_string(self):
        output = self.reporter.generate(SAMPLE_DATA)
        self.assertIn("<html", output)
        self.assertIn("Windows 11 Pro", output)

    def test_generate_file(self):
        with tempfile.NamedTemporaryFile(suffix=".html", delete=False) as f:
            path = f.name
        try:
            self.reporter.generate(SAMPLE_DATA, output_path=path)
            with open(path, "r", encoding="utf-8") as f:
                content = f.read()
            self.assertIn("Windows 11 Pro", content)
        finally:
            os.unlink(path)


class TestTextReporter(unittest.TestCase):
    def setUp(self):
        self.reporter = TextReporter()

    def test_generate_string(self):
        output = self.reporter.generate(SAMPLE_DATA)
        self.assertIn("Windows 11 Pro", output)

    def test_generate_file(self):
        with tempfile.NamedTemporaryFile(suffix=".txt", delete=False) as f:
            path = f.name
        try:
            self.reporter.generate(SAMPLE_DATA, output_path=path)
            with open(path, "r", encoding="utf-8") as f:
                content = f.read()
            self.assertIn("Windows 11 Pro", content)
        finally:
            os.unlink(path)


if __name__ == "__main__":
    unittest.main()
