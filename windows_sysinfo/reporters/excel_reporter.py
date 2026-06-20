"""Excel report generation using openpyxl with styled sheets per category."""

from datetime import datetime
from openpyxl import Workbook
from openpyxl.styles import Font, Alignment, PatternFill, Border, Side
from ..translations import _, set_lang

ROOT_COLORS = {
    "network": "1A237E", "hardware": "3949AB",
    "software": "E91E63", "system": "00796B",
    "database": "E65100", "db_scripts": "2E7D32",
    "c_drive": "6A1B9A", "drivers": "00838F",
}
SUB_COLORS = {
    "network": "5C6BC0", "hardware": "7986CB",
    "software": "F06292", "system": "26A69A",
    "database": "FF8F00", "db_scripts": "66BB6A",
    "c_drive": "AB47BC", "drivers": "00ACC1",
}
SEC_ORDER = [("network", "sec_network"), ("hardware", "sec_hardware"),
             ("software", "sec_software"), ("system", "sec_system"),
             ("database", "sec_database"), ("db_scripts", "sec_db_scripts"),
             ("c_drive", "sec_c_drive"), ("drivers", "sec_drivers")]

_THIN = Side(style="thin", color="CCCCCC")
_BORDER = Border(left=_THIN, right=_THIN, top=_THIN, bottom=_THIN)
_ROOT_FONT = Font(bold=True, size=13, color="FFFFFF")
_SUB_FONT = Font(bold=True, size=11, color="FFFFFF")
_HEADER_FONT = Font(bold=True, size=10, color="333333")
_DATA_FONT = Font(size=10)
_TITLE_FONT = Font(bold=True, size=14)
_DATE_FONT = Font(size=10)


class ExcelReporter:
    """Generate Excel workbook with one styled sheet per data category."""

    def __init__(self):
        self.wb = Workbook()

    def _root_fill(self, root_key):
        """Return a PatternFill for root-level headers."""
        return PatternFill(start_color=ROOT_COLORS.get(root_key, "555555"),
                           end_color=ROOT_COLORS.get(root_key, "555555"), fill_type="solid")

    def _sub_fill(self, root_key):
        """Return a PatternFill for sub-section headers."""
        return PatternFill(start_color=SUB_COLORS.get(root_key, "888888"),
                           end_color=SUB_COLORS.get(root_key, "888888"), fill_type="solid")

    def _write_root_section(self, ws, data, root_key, title):
        """Write a root-level section header and its data to a worksheet."""
        row = 1
        ws.cell(row=row, column=1, value=title).font = _ROOT_FONT
        ws.cell(row=row, column=1).fill = self._root_fill(root_key)
        ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=10)
        row += 1
        self._render(ws, data, root_key, row)

    def _render(self, ws, data, root_key, row=1):
        """Recursively write data into worksheet rows."""
        if isinstance(data, dict):
            for key, value in data.items():
                label = key.replace("_", " ").title()
                if isinstance(value, dict):
                    all_scalar = all(not isinstance(v, (dict, list)) for v in value.values())
                    ws.cell(row=row, column=1, value=label).font = _SUB_FONT
                    ws.cell(row=row, column=1).fill = self._sub_fill(root_key)
                    ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=10)
                    row += 1
                    if all_scalar:
                        if key == "environment":
                            ws.cell(row=row, column=1, value="Name").font = _HEADER_FONT
                            ws.cell(row=row, column=1).fill = PatternFill(start_color="EEEEEE", end_color="EEEEEE", fill_type="solid")
                            ws.cell(row=row, column=2, value="Value").font = _HEADER_FONT
                            ws.cell(row=row, column=2).fill = PatternFill(start_color="EEEEEE", end_color="EEEEEE", fill_type="solid")
                            for c in (1, 2):
                                ws.cell(row=row, column=c).border = _BORDER
                            row += 1
                            for i, (n, v) in enumerate(value.items()):
                                ws.cell(row=row, column=1, value=str(n)).font = _DATA_FONT
                                ws.cell(row=row, column=2, value=str(v)).font = _DATA_FONT
                                for c in (1, 2):
                                    ws.cell(row=row, column=c).border = _BORDER
                                    if i % 2 == 1:
                                        ws.cell(row=row, column=c).fill = PatternFill(
                                            start_color="F5F5F5", end_color="F5F5F5", fill_type="solid")
                                row += 1
                        else:
                            col = 1
                            for k in value:
                                ws.cell(row=row, column=col, value=k.replace("_", " ").title()).font = _HEADER_FONT
                                ws.cell(row=row, column=col).fill = PatternFill(
                                    start_color="EEEEEE", end_color="EEEEEE", fill_type="solid")
                                ws.cell(row=row, column=col).border = _BORDER
                                col += 1
                            row += 1
                            col = 1
                            for v in value.values():
                                ws.cell(row=row, column=col, value=str(v)).font = _DATA_FONT
                                ws.cell(row=row, column=col).border = _BORDER
                                col += 1
                            row += 1
                    else:
                        all_keys = set()
                        for v in value.values():
                            if isinstance(v, dict):
                                all_keys.update(v.keys())
                        all_keys = sorted(all_keys)
                        cols = ["Name"] + [k.replace("_", " ").title() for k in all_keys]
                        col = 1
                        for c in cols:
                            ws.cell(row=row, column=col, value=c).font = _HEADER_FONT
                            ws.cell(row=row, column=col).fill = PatternFill(
                                start_color="EEEEEE", end_color="EEEEEE", fill_type="solid")
                            ws.cell(row=row, column=col).border = _BORDER
                            col += 1
                        row += 1
                        for i, (n, item) in enumerate(value.items()):
                            col = 1
                            ws.cell(row=row, column=col, value=str(n)).font = _DATA_FONT
                            ws.cell(row=row, column=col).border = _BORDER
                            col += 1
                            for k in all_keys:
                                ws.cell(row=row, column=col, value=str(item.get(k, ""))).font = _DATA_FONT
                                ws.cell(row=row, column=col).border = _BORDER
                                if i % 2 == 1:
                                    ws.cell(row=row, column=col).fill = PatternFill(
                                        start_color="F5F5F5", end_color="F5F5F5", fill_type="solid")
                                col += 1
                            row += 1
                    row += 1
                elif isinstance(value, list):
                    ws.cell(row=row, column=1, value=label).font = _SUB_FONT
                    ws.cell(row=row, column=1).fill = self._sub_fill(root_key)
                    ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=10)
                    row += 1
                    if value and isinstance(value[0], dict):
                        # Check if this is an interfaces-style list with addresses
                        has_addresses = any("addresses" in item for item in value)
                        if has_addresses:
                            headers = ["Name", "MAC", "IP Address", "Subnet Mask", "Description"]
                            col = 1
                            for h in headers:
                                ws.cell(row=row, column=col, value=h).font = _HEADER_FONT
                                ws.cell(row=row, column=col).fill = PatternFill(
                                    start_color="EEEEEE", end_color="EEEEEE", fill_type="solid")
                                ws.cell(row=row, column=col).border = _BORDER
                                col += 1
                            row += 1
                            for i, item in enumerate(value):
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
                                vals = [name, mac, ipv4, subnet, desc]
                                col = 1
                                for v in vals:
                                    ws.cell(row=row, column=col, value=str(v)).font = _DATA_FONT
                                    ws.cell(row=row, column=col).border = _BORDER
                                    if i % 2 == 1:
                                        ws.cell(row=row, column=col).fill = PatternFill(
                                            start_color="F5F5F5", end_color="F5F5F5", fill_type="solid")
                                    col += 1
                                row += 1
                        else:
                            keys = []
                            seen = set()
                            for item in value:
                                for k in item:
                                    if k.lower() not in seen:
                                        seen.add(k.lower())
                                        keys.append(k)
                            col = 1
                            for k in keys:
                                ws.cell(row=row, column=col, value=k.replace("_", " ").title()).font = _HEADER_FONT
                                ws.cell(row=row, column=col).fill = PatternFill(
                                    start_color="EEEEEE", end_color="EEEEEE", fill_type="solid")
                                ws.cell(row=row, column=col).border = _BORDER
                                col += 1
                            row += 1
                            for i, item in enumerate(value):
                                col = 1
                                for k in keys:
                                    ws.cell(row=row, column=col, value=str(item.get(k, ""))).font = _DATA_FONT
                                    ws.cell(row=row, column=col).border = _BORDER
                                    if i % 2 == 1:
                                        ws.cell(row=row, column=col).fill = PatternFill(
                                            start_color="F5F5F5", end_color="F5F5F5", fill_type="solid")
                                    col += 1
                                row += 1
                    row += 1
                else:
                    ws.cell(row=row, column=1, value=label).font = Font(bold=True, size=10)
                    ws.cell(row=row, column=2, value=str(value)).font = _DATA_FONT
                    row += 1

    def generate(self, data, output_path=None, lang=None):
        """Generate Excel workbook and optionally save to file."""
        if lang:
            set_lang(lang)
        self.wb.remove(self.wb.active)
        for key, title_key in SEC_ORDER:
            if key not in data:
                continue
            ws = self.wb.create_sheet(title=_(title_key))
            ws.column_dimensions["A"].width = 35
            for col_letter in ("B", "C", "D", "E", "F", "G", "H", "I", "J"):
                ws.column_dimensions[col_letter].width = 25
            self._write_root_section(ws, data[key], key, _(title_key))
        if output_path:
            self.wb.save(output_path)
        return "Excel raporu olusturuldu"
