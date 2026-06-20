"""Command-line entry point for Windows System Information Export."""

import argparse
import sys
import os

if __name__ == "__main__" and not __package__:
    __package__ = "windows_sysinfo"
    sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from .collectors import NetworkCollector, HardwareCollector, SoftwareCollector, SystemCollector
from .reporters import JSONReporter, HTMLReporter, TextReporter, PDFReporter, ExcelReporter, DocxReporter
from .admin import is_admin, elevate


REPORTERS = {
    "json": JSONReporter,
    "html": HTMLReporter,
    "text": TextReporter,
    "pdf": PDFReporter,
    "excel": ExcelReporter,
    "docx": DocxReporter,
}


def collect_all():
    """Run all collectors and return combined data dict."""
    collectors = [
        ("network", NetworkCollector()),
        ("hardware", HardwareCollector()),
        ("software", SoftwareCollector()),
        ("system", SystemCollector()),
    ]
    data = {}
    for name, collector in collectors:
        try:
            data[name] = collector.collect()
        except Exception as e:
            data[name] = {"error": str(e)}
    return data


def main():
    """Parse CLI args, optionally launch GUI or collect data to file."""
    has_cli_args = any(a.startswith("-") for a in sys.argv[1:])

    if not has_cli_args or "--gui" in sys.argv:
        from .gui import SysInfoGUI
        app = SysInfoGUI()
        app.run()
        return 0

    parser = argparse.ArgumentParser(description="Windows System Information Export")
    parser.add_argument("--gui", action="store_true", help="Grafik arayuz ile baslat")
    parser.add_argument("-f", "--format", choices=list(REPORTERS.keys()), default="text",
                        help="Cikti formati (default: text)")
    parser.add_argument("-o", "--output", help="Cikti dosya yolu (opsiyonel)")
    parser.add_argument("--no-print", action="store_true",
                        help="Ciktiyi konsola yazdirma (sadece dosyaya kaydet)")
    parser.add_argument("--elevate", action="store_true",
                        help="Admin yetkisi ile yeniden baslat")
    args = parser.parse_args()

    if args.elevate:
        if not is_admin():
            print("Admin yetkisi isteniyor...", file=sys.stderr)
            elevate()
            return
        else:
            print("Zaten admin yetkisi ile calisiliyor.", file=sys.stderr)

    if not is_admin():
        print("Uyari: Program kullanici yetkisi ile calisiyor. Bazi bilgiler alinamayabilir.",
              file=sys.stderr)
        print("Admin yetkisi icin: sysinfo --elevate", file=sys.stderr)

    data = collect_all()

    reporter_class = REPORTERS[args.format]
    reporter = reporter_class()
    result = reporter.generate(data, output_path=args.output)

    if not args.no_print:
        print(result)

    if args.output:
        print(f"\nRapor kaydedildi: {args.output}", file=sys.stderr)


if __name__ == "__main__":
    main()
