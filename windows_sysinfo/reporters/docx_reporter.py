"""Word document report generation using python-docx."""

from datetime import datetime
from docx import Document
from docx.shared import Pt, Inches, RGBColor, Cm
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn

ROOT_COLORS = {
    "network": "1A237E", "hardware": "3949AB",
    "software": "E91E63", "system": "00796B",
}
SUB_COLORS = {
    "network": "5C6BC0", "hardware": "7986CB",
    "software": "F06292", "system": "26A69A",
}
SEC_ORDER = [("network", "A\u011e"), ("hardware", "DONANIM"),
             ("software", "YAZILIM"), ("system", "S\u0130STEM")]


class DocxReporter:
    """Generate Word document report from collected data."""

    def __init__(self):
        self.doc = Document()

    def _set_shading(self, cell_or_paragraph, color_hex):
        """Apply background shading to a paragraph element."""
        shading = cell_or_paragraph.paragraph_format if hasattr(cell_or_paragraph, "paragraph_format") else None
        el = cell_or_paragraph._element
        pPr = el.find(qn("w:pPr"))
        if pPr is None:
            pPr = el.makeelement(qn("w:pPr"), {})
            el.insert(0, pPr)
        shd = pPr.find(qn("w:shd"))
        if shd is None:
            shd = el.makeelement(qn("w:shd"), {})
            pPr.append(shd)
        shd.set(qn("w:fill"), color_hex)
        shd.set(qn("w:val"), "clear")

    def _add_root_head(self, title, root_key):
        """Add a root-level section header paragraph with color."""
        p = self.doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        run = p.add_run(f"  {title}")
        run.bold = True
        run.font.size = Pt(14)
        run.font.color.rgb = RGBColor(255, 255, 255)
        self._set_shading(p, ROOT_COLORS.get(root_key, "555555"))
        p.paragraph_format.space_before = Pt(6)
        p.paragraph_format.space_after = Pt(4)

    def _add_sub_head(self, title, root_key):
        """Add a sub-section header paragraph with color."""
        p = self.doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        run = p.add_run(f"  {title}")
        run.bold = True
        run.font.size = Pt(11)
        run.font.color.rgb = RGBColor(255, 255, 255)
        self._set_shading(p, SUB_COLORS.get(root_key, "888888"))
        p.paragraph_format.space_before = Pt(4)
        p.paragraph_format.space_after = Pt(2)

    def _add_table(self, headers, rows):
        """Add a table with headers and row data to the document."""
        if not headers:
            return
        table = self.doc.add_table(rows=1 + len(rows), cols=len(headers))
        table.style = "Table Grid"
        for i, h in enumerate(headers):
            cell = table.rows[0].cells[i]
            cell.text = h
            for paragraph in cell.paragraphs:
                for run in paragraph.runs:
                    run.bold = True
                    run.font.size = Pt(9)
        for r, row_data in enumerate(rows):
            for c, val in enumerate(row_data):
                cell = table.rows[r + 1].cells[c]
                cell.text = str(val)
                for paragraph in cell.paragraphs:
                    for run in paragraph.runs:
                        run.font.size = Pt(9)
        self.doc.add_paragraph()

    def _render(self, data, root_key=""):
        """Recursively render data dict/list into document paragraphs and tables."""
        if isinstance(data, dict):
            for key, value in data.items():
                label = key.replace("_", " ").title()
                rk = root_key or key
                if isinstance(value, dict):
                    all_scalar = all(not isinstance(v, (dict, list)) for v in value.values())
                    self._add_sub_head(label, rk)
                    if all_scalar:
                        if key == "environment":
                            self._add_table(["Name", "Value"],
                                            [[str(n), str(v)] for n, v in value.items()])
                        else:
                            self._add_table(
                                [k.replace("_", " ").title() for k in value],
                                [[str(v) for v in value.values()]],
                            )
                    else:
                        all_keys = set()
                        for v in value.values():
                            if isinstance(v, dict):
                                all_keys.update(v.keys())
                        all_keys = sorted(all_keys)
                        headers = ["Name"] + [k.replace("_", " ").title() for k in all_keys]
                        rows = []
                        for n, item in value.items():
                            rows.append([str(n)] + [str(item.get(k, "")) for k in all_keys])
                        self._add_table(headers, rows)
                elif isinstance(value, list):
                    self._add_sub_head(label, rk)
                    if value and isinstance(value[0], dict):
                        has_addresses = any("addresses" in item for item in value)
                        if has_addresses:
                            headers = ["Name", "MAC", "IP Address", "Subnet Mask", "Description"]
                            rows = []
                            for item in value:
                                name = item.get("name", "")
                                desc = item.get("description", "")
                                mac = ""
                                ipv4 = ""
                                subnet = ""
                                for addr in item.get("addresses", []):
                                    fam = str(addr.get("family", ""))
                                    if fam in ("-1", "6"):
                                        mac = addr.get("address", "")
                                    elif fam == "2":
                                        ipv4 = addr.get("address", "")
                                        subnet = addr.get("netmask", "")
                                rows.append([name, mac, ipv4, subnet, desc])
                            self._add_table(headers, rows)
                        else:
                            keys = []
                            seen = set()
                            for item in value:
                                for k in item:
                                    if k.lower() not in seen:
                                        seen.add(k.lower())
                                        keys.append(k)
                            self._add_table(
                                [k.replace("_", " ").title() for k in keys],
                                [[str(item.get(k, "")) for k in keys] for item in value],
                            )
                else:
                    p = self.doc.add_paragraph()
                    run_l = p.add_run(f"{label}: ")
                    run_l.bold = True
                    run_l.font.size = Pt(10)
                    run_v = p.add_run(str(value))
                    run_v.font.size = Pt(10)

    def generate(self, data, output_path=None, **kwargs):
        """Generate Word document and optionally save to file."""
        title = self.doc.add_heading("Windows System Information Export", level=0)
        title.alignment = WD_ALIGN_PARAGRAPH.CENTER
        self.doc.add_paragraph(f"Olusturulma: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        for key, title_text in SEC_ORDER:
            if key not in data:
                continue
            self._add_root_head(title_text, key)
            self._render(data[key], key)
        if output_path:
            self.doc.save(output_path)
        return "Word raporu olusturuldu"
