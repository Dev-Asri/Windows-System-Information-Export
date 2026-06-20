"""Plain text report generation."""

from datetime import datetime


class TextReporter:
    """Generate plain text report from collected data."""

    def generate(self, data, output_path=None, **kwargs):
        lines = ["=" * 60,
                 f"  WINDOWS SISTEM BILGI RAPORU",
                 f"  Olusturulma: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
                 "=" * 60]
        self._render_dict(data, lines, 0)
        output = "\n".join(lines)
        if output_path:
            with open(output_path, "w", encoding="utf-8") as f:
                f.write(output)
        return output

    def _render_dict(self, data, lines, indent):
        """Recursively render data dict into a list of text lines."""
        prefix = "  " * indent
        for key, value in data.items():
            formatted_key = key.replace("_", " ").title()
            if isinstance(value, dict):
                lines.append(f"\n{prefix}[ {formatted_key} ]")
                self._render_dict(value, lines, indent + 1)
            elif isinstance(value, list):
                lines.append(f"\n{prefix}{formatted_key}:")
                for i, item in enumerate(value):
                    if isinstance(item, dict):
                        lines.append(f"{prefix}  #{i + 1}")
                        self._render_dict(item, lines, indent + 2)
                    else:
                        lines.append(f"{prefix}  - {item}")
            else:
                lines.append(f"{prefix}{formatted_key}: {value}")
