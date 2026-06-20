"""HTML report generation with styled sections and tables."""

import html
from datetime import datetime


class HTMLReporter:
    """Generate styled HTML report from collected data."""

    def generate(self, data, output_path=None, **kwargs):
        sections = self._render(data, 1)
        html_content = f"""<!DOCTYPE html>
<html lang="tr">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Windows System Information Export</title>
<style>
  * {{ margin: 0; padding: 0; box-sizing: border-box; }}
  body {{ font-family: 'Segoe UI', Arial, sans-serif; background: linear-gradient(135deg, #e8eaf6 0%, #f5f5f5 100%); color: #333; padding: 30px; }}
  .container {{ max-width: 1200px; margin: 0 auto; }}
  .report-header {{ background: linear-gradient(135deg, #1a237e 0%, #283593 100%); color: #fff; padding: 30px 40px; border-radius: 12px 12px 0 0; box-shadow: 0 4px 15px rgba(0,0,0,0.2); }}
  .report-header h1 {{ font-size: 28px; font-weight: 300; letter-spacing: 1px; }}
  .report-header p {{ font-size: 13px; opacity: 0.8; margin-top: 8px; }}
  .report-body {{ background: #fff; padding: 20px 30px; box-shadow: 0 2px 10px rgba(0,0,0,0.08); }}
  .section {{ margin-bottom: 25px; border: 1px solid #e0e0e0; border-radius: 8px; overflow: hidden; }}
  .section-header {{ background: linear-gradient(135deg, #3949ab 0%, #5c6bc0 100%); color: #fff; padding: 12px 18px; font-size: 16px; font-weight: 600; letter-spacing: 0.5px; }}
  .subsection {{ margin: 10px 15px; border: 1px solid #e8e8e8; border-radius: 6px; overflow: hidden; }}
  .subsection-header {{ background: linear-gradient(135deg, #7986cb 0%, #9fa8da 100%); color: #fff; padding: 8px 14px; font-size: 13px; font-weight: 600; }}
  table {{ width: 100%; border-collapse: collapse; }}
  th {{ background: #f0f0f0; color: #555; font-size: 12px; text-transform: uppercase; letter-spacing: 0.5px; padding: 8px 12px; text-align: left; border-bottom: 2px solid #ddd; }}
  td {{ padding: 7px 12px; border-bottom: 1px solid #f0f0f0; font-size: 13px; }}
  tr:nth-child(even) td {{ background: #fafafa; }}
  tr:hover td {{ background: #e8eaf6; }}
  .item-card {{ display: inline-block; background: #e8eaf6; color: #283593; padding: 3px 10px; border-radius: 12px; font-size: 12px; margin: 2px; }}
  .report-footer {{ background: #f5f5f5; padding: 15px 30px; border-radius: 0 0 12px 12px; text-align: center; color: #999; font-size: 12px; border-top: 1px solid #e0e0e0; }}
  @media print {{ body {{ background: #fff; padding: 0; }} .report-header {{ border-radius: 0; }} }}
</style>
</head>
<body>
<div class="container">
<div class="report-header">
<h1>Windows System Information Export</h1>
<p>Oluşturulma: {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}</p>
</div>
<div class="report-body">
{sections}
</div>
<div class="report-footer">Windows System Information Export &mdash; Açık Kaynak Proje</div>
</div>
</body>
</html>"""
        if output_path:
            with open(output_path, "w", encoding="utf-8") as f:
                f.write(html_content)
        return html_content

    def _render(self, data, level=1):
        """Recursively render data dict/list into HTML section strings."""
        parts = []
        if isinstance(data, dict):
            for key, value in data.items():
                label = key.replace("_", " ").title()
                if isinstance(value, (dict, list)):
                    if level == 1:
                        parts.append(f'<div class="section">')
                        parts.append(f'<div class="section-header">{html.escape(label)}</div>')
                        parts.append(self._render(value, level + 1))
                        parts.append('</div>')
                    else:
                        parts.append(f'<div class="subsection">')
                        parts.append(f'<div class="subsection-header">{html.escape(label)}</div>')
                        parts.append(self._render(value, level + 1))
                        parts.append('</div>')
                else:
                    parts.append(self._row(label, value))
        elif isinstance(data, list):
            if all(isinstance(i, dict) for i in data):
                cols = set()
                for item in data:
                    cols.update(item.keys())
                cols = sorted(cols)
                rows = []
                for item in data:
                    cells = "".join(f"<td>{self._val(item.get(c, ''))}</td>" for c in cols)
                    rows.append(f"<tr>{cells}</tr>")
                headers = "".join(f"<th>{c.replace('_',' ').title()}</th>" for c in cols)
                parts.append(f'<table><thead><tr>{headers}</tr></thead><tbody>{"".join(rows)}</tbody></table>')
            else:
                for item in data:
                    if isinstance(item, dict):
                        parts.append(self._render(item, level))
                    else:
                        parts.append(f'<span class="item-card">{html.escape(str(item))}</span>')
        return "".join(parts)

    def _row(self, label, value):
        """Render a single key-value row as an HTML table row."""
        return f"<table><tr><td style='width:30%;font-weight:600;color:#555'>{html.escape(label)}</td><td>{self._val(value)}</td></tr></table>"

    def _val(self, value):
        """Escape a value as safe HTML string."""
        return html.escape(str(value))
