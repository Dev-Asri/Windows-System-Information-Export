"""PDF report generation using FPDF (A3 landscape, Helvetica)."""

import unicodedata
from datetime import datetime
from fpdf import FPDF
from ..translations import _, set_lang, get_lang

_TR_MAP = str.maketrans({
    'ı': 'i', 'ğ': 'g', 'ü': 'u', 'ş': 's', 'ö': 'o', 'ç': 'c',
    'İ': 'I', 'Ğ': 'G', 'Ü': 'U', 'Ş': 'S', 'Ö': 'O', 'Ç': 'C',
    'ə': 'e', 'Ə': 'E', '–': '-', '—': '-', 'ʼ': "'", 'ʹ': "'",
})

def _s(text):
    """Convert text to safe ASCII for PDF output."""
    text = str(text).translate(_TR_MAP)
    # Replace characters outside Latin-1 range (Helvetica limitation)
    result = []
    for ch in text:
        if ord(ch) <= 255:
            result.append(ch)
        else:
            approx = unicodedata.normalize('NFKD', ch).encode('ascii', 'ignore').decode('ascii')
            result.append(approx if approx else '?')
    return ''.join(result)

ROOT_COLORS = {
    "network": (26, 35, 126), "hardware": (57, 73, 171),
    "software": (233, 30, 99), "system": (0, 121, 107),
    "database": (230, 81, 0), "db_scripts": (46, 125, 50),
    "c_drive": (106, 27, 154), "drivers": (0, 131, 143),
}
SUB_COLORS = {
    "network": (92, 107, 192), "hardware": (121, 134, 203),
    "software": (240, 98, 146), "system": (38, 166, 154),
    "database": (255, 143, 0), "db_scripts": (102, 187, 106),
    "c_drive": (171, 71, 188), "drivers": (0, 172, 193),
}
SEC_ORDER = [("network", "sec_network"), ("hardware", "sec_hardware"),
             ("software", "sec_software"), ("system", "sec_system"),
             ("database", "sec_database"), ("db_scripts", "sec_db_scripts"),
             ("c_drive", "sec_c_drive"), ("drivers", "sec_drivers")]


class PDFReporter(FPDF):
    """Generate PDF reports with colored sections and tables."""

    def __init__(self):
        super().__init__(orientation="L", format="A3")
        self.set_auto_page_break(auto=True, margin=15)

    def header(self):
        """PDF header (currently empty)."""
        pass

    def footer(self):
        """PDF footer with centered page number."""
        self.set_y(-15)
        self.set_font("Helvetica", "I", 8)
        self.set_text_color(180, 180, 180)
        self.cell(0, 10, _s(f"Sayfa {self.page_no()}/{{nb}}"), align="C")

    def _root_head(self, title, root_key):
        """Render a root-level section header with color."""
        c = ROOT_COLORS.get(root_key, (80, 80, 80))
        self.set_fill_color(*c)
        self.set_text_color(255, 255, 255)
        self.set_font("Helvetica", "B", 13)
        self.cell(self.epw, 9, _s(f"  {title}"), fill=True, new_x="LMARGIN", new_y="NEXT")
        self.set_text_color(50, 50, 50)
        self.ln(2)

    def _sub_head(self, title, root_key):
        """Render a sub-section header with color."""
        c = SUB_COLORS.get(root_key, (150, 150, 150))
        self.set_fill_color(*c)
        self.set_text_color(255, 255, 255)
        self.set_font("Helvetica", "B", 10)
        self.cell(self.epw, 7, _s(f"  {title}"), fill=True, new_x="LMARGIN", new_y="NEXT")
        self.set_text_color(50, 50, 50)
        self.ln(1)

    def _table_header(self, cols, fill_color):
        """Render a table header row with colored cells."""
        col_w = self.epw / max(len(cols), 1)
        self.set_font("Helvetica", "B", 8)
        self.set_fill_color(*fill_color)
        self.set_text_color(255, 255, 255)
        for c in cols:
            self.cell(col_w, 7, _s(f" {c}"), border=1, fill=True, new_x="RIGHT", new_y="TOP")
        self.set_text_color(50, 50, 50)
        self.ln()

    def _table_row(self, values, col_w, fill=False):
        """Render a single table row with optional alternating fill."""
        self.set_font("Helvetica", "", 8)
        if fill:
            self.set_fill_color(245, 245, 250)
        for v in values:
            self.cell(col_w, 5.5, _s(f" {str(v)[:60]}"), border=1, fill=fill,
                      new_x="RIGHT", new_y="TOP")
        self.ln()

    def _single_row_table(self, data, root_key):
        """Render a single-row table from a flat dict."""
        if not data:
            return
        cols = [k.replace("_", " ").title() for k in data]
        self._table_header(cols, SUB_COLORS.get(root_key, (150, 150, 150)))
        self._table_row([str(v) for v in data.values()], self.epw / len(cols))
        self.ln(2)

    def _list_table(self, data, root_key):
        """Render a multi-row table from a list of dicts."""
        if not data:
            return
        has_addresses = any("addresses" in item for item in data if isinstance(item, dict))
        if has_addresses:
            cols = ["Name", "MAC", "IP Address", "Subnet Mask", "Description"]
            col_w = self.epw / 5
            self._table_header(cols, SUB_COLORS.get(root_key, (150, 150, 150)))
            for i, item in enumerate(data):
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
                self._table_row(vals, col_w, fill=(i % 2 == 0))
            self.ln(2)
            return
        keys = []
        seen = set()
        for item in data:
            if isinstance(item, dict):
                for k in item:
                    if k.lower() not in seen:
                        seen.add(k.lower())
                        keys.append(k)
        if not keys:
            return
        cols = [k.replace("_", " ").title() for k in keys]
        col_w = self.epw / len(cols)
        self._table_header(cols, SUB_COLORS.get(root_key, (150, 150, 150)))
        for i, item in enumerate(data):
            vals = [str(item.get(k, "")) for k in keys]
            self._table_row(vals, col_w, fill=(i % 2 == 0))
        self.ln(2)

    def _dict_table(self, data, root_key):
        """Render a two-column or multi-column table from a dict."""
        if not data:
            return
        has_sub = any(isinstance(v, dict) for v in data.values())
        if has_sub:
            all_keys = set()
            for v in data.values():
                if isinstance(v, dict):
                    all_keys.update(v.keys())
            all_keys = sorted(all_keys)
            cols = ["Name"] + [k.replace("_", " ").title() for k in all_keys]
            col_w = self.epw / len(cols)
            self._table_header(cols, SUB_COLORS.get(root_key, (150, 150, 150)))
            for i, (name, item) in enumerate(data.items()):
                if not isinstance(item, dict):
                    continue
                vals = [name] + [str(item.get(k, "")) for k in all_keys]
                self._table_row(vals, col_w, fill=(i % 2 == 0))
        else:
            self._table_header(["Name", "Value"], SUB_COLORS.get(root_key, (150, 150, 150)))
            col_w = self.epw / 2
            for i, (name, value) in enumerate(data.items()):
                self._table_row([name, str(value)], col_w, fill=(i % 2 == 0))
        self.ln(2)

    def _render(self, data, root_key=""):
        """Recursively render data dict/list into PDF sections."""
        if isinstance(data, dict):
            for key, value in data.items():
                label = key.replace("_", " ").title()
                rk = root_key or key
                if isinstance(value, dict):
                    all_scalar = all(not isinstance(v, (dict, list)) for v in value.values())
                    if all_scalar:
                        self._sub_head(label, rk)
                        if key == "environment":
                            self._dict_table(value, rk)
                        else:
                            self._single_row_table(value, rk)
                    else:
                        if key == "io_counters":
                            self._sub_head(label, rk)
                            self._dict_table(value, rk)
                        else:
                            self._render(value, rk)
                elif isinstance(value, list):
                    self._sub_head(label, rk)
                    if value and isinstance(value[0], dict):
                        self._list_table(value, rk)
                else:
                    self.set_font("Helvetica", "B", 9)
                    self.cell(self.epw * 0.35, 6, _s(f" {label}:"), new_x="RIGHT", new_y="TOP")
                    self.set_font("Helvetica", "", 9)
                    self.cell(self.epw * 0.65, 6, _s(str(value)), new_x="LMARGIN", new_y="NEXT")
                    self.ln(1)

    def generate(self, data, output_path=None, lang=None):
        """Generate PDF report and optionally write to file."""
        if lang:
            set_lang(lang)
        self.alias_nb_pages()
        self.add_page()
        self.set_fill_color(26, 35, 126)
        self.rect(0, 0, self.w, 32, "F")
        self.set_text_color(255, 255, 255)
        self.set_font("Helvetica", "", 18)
        self.set_y(6)
        self.cell(0, 10, _s(_("report_title")), align="C", new_x="LMARGIN", new_y="NEXT")
        self.set_font("Helvetica", "", 8)
        self.set_y(18)
        self.cell(0, 6, _s(f"Olusturulma: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"),
                 align="C", new_x="LMARGIN", new_y="NEXT")
        self.set_y(32)
        self.set_text_color(50, 50, 50)
        self.ln(3)
        for key, title_key in SEC_ORDER:
            if key not in data:
                continue
            self._root_head(_(title_key), key)
            self._render(data[key], key)
        if output_path:
            self.output(output_path)
        return self.output()
