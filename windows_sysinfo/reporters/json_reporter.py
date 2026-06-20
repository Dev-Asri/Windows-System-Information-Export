"""JSON report generation."""

import json


class JSONReporter:
    """Generate JSON string or file from collected data."""

    def __init__(self, indent=2):
        self.indent = indent

    def generate(self, data, output_path=None, **kwargs):
        """Serialize data to JSON and optionally write to file."""
        output = json.dumps(data, indent=self.indent, default=str, ensure_ascii=False)
        if output_path:
            with open(output_path, "w", encoding="utf-8") as f:
                f.write(output)
        return output
