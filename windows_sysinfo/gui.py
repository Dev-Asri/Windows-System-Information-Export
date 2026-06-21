"""Tkinter GUI, HTTP report server, and interactive HTML report generator."""

import tkinter as tk
from tkinter import ttk, messagebox
import threading
import os
import sys
from datetime import datetime
import pythoncom
import json
import webbrowser
from http.server import HTTPServer, BaseHTTPRequestHandler
import socket

from .collectors import NetworkCollector, HardwareCollector, SoftwareCollector, SystemCollector, DataCollector
from .reporters import TextReporter, JSONReporter, HTMLReporter, PDFReporter, ExcelReporter
from .admin import is_admin, elevate
from .translations import _, set_lang, save_lang, load_lang, get_lang, LANGUAGES

class AnimatedProgressbar(tk.Canvas):
    """Custom progress bar: completed portion fixed (green), remaining portion has
    an indeterminate-style bar that sweeps from the filled edge to 100% and back."""

    def __init__(self, parent, height=20, **kwargs):
        super().__init__(parent, height=height, highlightthickness=0, **kwargs)
        self._value = 0
        self._max = 100
        self._animating = False
        self._anim_step = 0
        self._anim_dir = 1
        self._anim_id = None
        self._pack_info = None
        self.configure(bg="#e0e0e0", bd=0)
        self.bind("<Configure>", lambda e: self._redraw())

    def configure(self, value=None, maximum=None, **kwargs):
        if value is not None:
            self._value = value
        if maximum is not None:
            self._max = maximum
        if kwargs:
            super().configure(**kwargs)
        self._redraw()

    def start(self):
        self._animating = True
        self._anim_step = 0
        self._anim_dir = 1
        self._animate()

    def stop(self):
        self._animating = False
        if self._anim_id:
            self.after_cancel(self._anim_id)
            self._anim_id = None

    def pack(self, **kwargs):
        self._pack_info = kwargs
        super().pack(**kwargs)

    def pack_forget(self):
        self.stop()
        self._pack_info = None
        super().pack_forget()

    def _redraw(self):
        w = self.winfo_width()
        h = self.winfo_height()
        self.delete("all")
        if w < 10 or h < 2:
            return
        filled = int(w * min(self._value, self._max) / self._max)
        # background
        self.create_rectangle(0, 0, w, h, fill="#d0d0d0", outline="#a0a0a0")
        # fixed completed portion
        if filled > 0:
            self.create_rectangle(0, 0, filled, h, fill="#4caf50", outline="")
        # indeterminate bar on unfilled portion (sweeps filled-edge → 100% → back)
        if self._animating and filled < w:
            bw = max(w // 5, 30)
            available = w - filled
            pos = filled + int((available - bw) * self._anim_step / 100)
            self.create_rectangle(pos, 0, pos + bw, h, fill="#81c784", outline="")

    def _animate(self):
        if not self._animating:
            return
        self._anim_step += self._anim_dir * 2
        if self._anim_step >= 100:
            self._anim_step = 100
            self._anim_dir = -1
        elif self._anim_step <= 0:
            self._anim_step = 0
            self._anim_dir = 1
        self._redraw()
        self._anim_id = self.after(30, self._animate)


REPORTER_MAP = {
    "HTML (.html)": (HTMLReporter, ".html"),
    "PDF (.pdf)": (PDFReporter, ".pdf"),
    "Excel (.xlsx)": (ExcelReporter, ".xlsx"),
    "JSON (.json)": (JSONReporter, ".json"),
    "Metin (.txt)": (TextReporter, ".txt"),
}
ROOT_COLORS = {"network": "#1a237e", "hardware": "#3949ab", "software": "#e91e63",
               "system": "#00796b", "database": "#e65100", "db_scripts": "#2e7d32",
               "drivers": "#00838f"}

SUB_COLORS = {"network": "#5c6bc0", "hardware": "#7986cb", "software": "#f06292",
              "system": "#26a69a", "database": "#ff8f00", "db_scripts": "#66bb6a",
              "drivers": "#00acc1"}
SEC_ORDER = [("network", "sec_network"), ("hardware", "sec_hardware"),
             ("software", "sec_software"), ("system", "sec_system"),
             ("database", "sec_database"), ("db_scripts", "sec_db_scripts"),
             ("drivers", "sec_drivers")]


def _path_checked(path, checked):
    """Check if a data path is selected, inheriting from ancestors."""
    if path in checked:
        return checked[path]
    parts = path.replace("[", ".[").split(".")
    for i in range(len(parts) - 1, 0, -1):
        ancestor = ".".join(parts[:i]).replace(".[", "[")
        if ancestor in checked:
            return checked[ancestor]
    return True


def _get_selected(data, checked):
    """Filter data dict based on checked selections."""
    def walk(data, path=""):
        if isinstance(data, dict):
            r = {}
            for k, v in data.items():
                sp = f"{path}.{k}" if path else k
                if isinstance(v, (list, dict)):
                    c = walk(v, sp)
                    if c is not None:
                        r[k] = c
                else:
                    if not _path_checked(sp, checked):
                        continue
                    r[k] = v
            return r if r else None
        elif isinstance(data, list):
            items = []
            for i, item in enumerate(data):
                sp = f"{path}[{i}]"
                if not _path_checked(sp, checked):
                    continue
                c = walk(item, sp)
                if c is not None:
                    items.append(c)
            return items if items else None
        return data

    f = {}
    for k in ["network", "hardware", "software", "system", "database", "db_scripts", "drivers"]:
        if k in data:
            d = walk(data[k], k)
            if d:
                f[k] = d
    return f


class ReportHTTPHandler(BaseHTTPRequestHandler):
    """HTTP request handler for serving the interactive report and export API."""
    config = {}

    def do_GET(self):
        if self.path == "/" or self.path == "/report":
            self._serve_html()
        elif self.path == "/status":
            self._send_json({"status": "ready", "server": "Windows System Information Export Server"})
        else:
            self.send_error(404)

    def do_POST(self):
        if self.path == "/export":
            self._handle_export()
        else:
            self.send_error(404)

    def _serve_html(self):
        html = self.config.get("html", "<h1>No report data</h1>")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Cache-Control", "no-cache, no-store")
        self.end_headers()
        self.wfile.write(html.encode("utf-8"))

    def _handle_export(self):
        """Handle POST /export: generate report file from JSON request."""
        try:
            length = int(self.headers.get("Content-Length", 0))
            body = self.rfile.read(length)
            req = json.loads(body.decode("utf-8"))

            selections = req.get("selections", {})
            fmt_key = req.get("format", "HTML (.html)")

            if fmt_key not in REPORTER_MAP:
                self._send_json({"status": "error", "message": _("status_error", msg="") + "Invalid format"})
                return

            cls, ext = REPORTER_MAP[fmt_key]
            data = self.config.get("data", {})

            selected = _get_selected(data, selections)

            out_dir = self.config.get("output_dir", os.getcwd())
            hostname = (data.get("network", {}).get("hostname", "") or "").replace(" ", "_")
            safe_host = "".join(c for c in hostname if c.isalnum() or c in "_-.").strip(".")
            prefix = f"{safe_host}_" if safe_host else ""
            fname = f"{prefix}System_Information_Export{ext}"
            output_path = os.path.join(out_dir, fname)

            lang = self.config.get("lang", "tr")
            if fmt_key == "HTML (.html)":
                static_fn = self.config.get("static_html_fn")
                if static_fn:
                    html = static_fn(selected)
                    with open(output_path, "w", encoding="utf-8") as f:
                        f.write(html)
                else:
                    cls().generate(selected, output_path=output_path)
            else:
                cls().generate(selected, output_path=output_path, lang=lang)

            self._send_json({"status": "ok", "path": output_path, "file": fname})
        except Exception as e:
            self._send_json({"status": "error", "message": str(e)})

    def _send_json(self, data):
        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        self.wfile.write(json.dumps(data, ensure_ascii=False).encode("utf-8"))

    def log_message(self, fmt, *args):
        pass


def _find_free_port():
    """Find and return a free TCP port on localhost."""
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


def _escape(s):
    """Escape a string for safe inclusion in HTML."""
    return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;").replace("'", "&#39;")


class SysInfoGUI:
    """Main Tkinter GUI window for system information collection and reporting."""

    def __init__(self):
        self.root = tk.Tk()
        self.root.title(_("app_title"))
        icon_path = os.path.join(os.path.dirname(__file__), "app.ico")
        if os.path.exists(icon_path):
            try:
                self.root.iconbitmap(default=icon_path)
            except Exception:
                pass
        self.root.geometry("900x620")
        self.root.minsize(800, 560)
        self.root.resizable(True, True)
        self.root.configure(bg="#f0f0f0")
        self.data = {}
        self.collect_ready = False
        self.collecting = False
        self.server = None
        load_lang()
        self._rebuild_ui()
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

    def _on_close(self):
        """Stop the HTTP server and destroy the window."""
        self._stop_server()
        self.root.destroy()

    def _stop_server(self):
        """Shut down the HTTP server in a background thread."""
        if self.server:
            t = threading.Thread(target=self.server.shutdown, daemon=True)
            t.start()

    def _rebuild_ui(self):
        """Destroy and rebuild the UI to reflect current language."""
        for w in self.root.winfo_children():
            w.destroy()
        self._build_ui()

    def _build_ui(self):
        """Build the main Tkinter user interface."""
        main = ttk.Frame(self.root, padding=14)
        main.pack(fill=tk.BOTH, expand=True)

        # --- Header with title, language selector, and about info ---
        top = ttk.Frame(main)
        top.pack(fill=tk.X, pady=(0, 8))
        header_frame = ttk.Frame(top)
        header_frame.pack(fill=tk.X)
        ttk.Label(header_frame, text=_("app_title"),
                  font=("Segoe UI", 15, "bold"), foreground="#1a237e").pack(side=tk.LEFT)

        right_frame = ttk.Frame(header_frame)
        right_frame.pack(side=tk.RIGHT)
        self.lang_var = tk.StringVar(value=get_lang())
        lang_frame = ttk.Frame(right_frame)
        lang_frame.pack(side=tk.TOP, anchor=tk.E)
        for code, __ in LANGUAGES:
            rb = ttk.Radiobutton(lang_frame, text=code.upper(), value=code,
                                 variable=self.lang_var,
                                 command=lambda c=code: self._change_lang(c))
            rb.pack(side=tk.LEFT, padx=1)
        about_text = _("about_text").replace("\n", " | ")
        ttk.Label(right_frame, text=about_text,
                  font=("Segoe UI", 8), foreground="#888").pack(side=tk.TOP, anchor=tk.E, pady=(1, 0))

        # --- Progress bar (hidden until collection starts) ---
        self.prog = AnimatedProgressbar(main, height=20)

        # --- Category selection ---
        cat_frame = ttk.LabelFrame(main, text=_("categories"), padding=10)
        self._cat_frame = cat_frame
        cat_frame.pack(fill=tk.X, pady=(0, 8))

        self.cb_vars = {}
        self.cb_widgets = {}
        CATS = [("network", "category_network", "#1a237e", "\ud83c\udf10"),
                ("hardware", "category_hardware", "#3949ab", "\ud83d\udcbb"),
                ("software", "category_software", "#e91e63", "\ud83d\udce6"),
                ("system", "category_system", "#00796b", "\u2699\ufe0f"),
                ("database", "category_database", "#e65100", "\ud83d\uddc4\ufe0f"),
                ("db_scripts", "category_db_scripts", "#2e7d32", "\ud83d\udcdc"),
                ("drivers", "category_drivers", "#00838f", "\ud83d\udcc0"),
                ("c_drive", "category_c_drive", "#6a1b9a", "\ud83d\udcbd")]
        for i, (key, label_key, color, icon) in enumerate(CATS):
            row, col = divmod(i, 4)
            cell = ttk.Frame(cat_frame)
            cell.grid(row=row, column=col, sticky=tk.W, padx=(10, 0), pady=(2, 2))
            var = tk.BooleanVar(value=True)
            self.cb_vars[key] = var
            txt = f"{icon}{_(label_key)}" if key == "database" else f" {icon} {_(label_key)}"
            if key == "c_drive":
                cb = ttk.Checkbutton(cell, text=txt, variable=var,
                                     style=f"{key}.TCheckbutton")
                cb.pack(anchor=tk.W)
                self.cb_widgets[key] = cb
                self.cd_include_var = tk.BooleanVar(value=False)
                sub_frame = ttk.Frame(cell)
                sub_frame.pack(anchor=tk.W, padx=(18, 0))
                self.cd_sub_cb = ttk.Checkbutton(sub_frame, text=_("c_drive_include_files"),
                                                 variable=self.cd_include_var,
                                                 style="c_drive_sub.TCheckbutton")
                self.cd_sub_cb.pack(anchor=tk.W)
                ttk.Style().configure("c_drive_sub.TCheckbutton", foreground="#9c27b0",
                                      font=("Segoe UI", 8))
            else:
                cb = ttk.Checkbutton(cell, text=txt, variable=var,
                                     style=f"{key}.TCheckbutton")
                cb.pack(anchor=tk.W)
                self.cb_widgets[key] = cb
            ttk.Style().configure(f"{key}.TCheckbutton", foreground=color, font=("Segoe UI", 10))

        # --- Action buttons ---
        btn_frame = ttk.Frame(main)
        btn_frame.pack(fill=tk.X, pady=(0, 4))
        self.coll_btn = ttk.Button(btn_frame, text=_("collect_btn"), command=self._start,
                                   style="Accent.TButton")
        self.coll_btn.pack(side=tk.LEFT)

        # --- Log area ---
        log_frame = ttk.LabelFrame(main, text=_("log_label"), padding=4)
        log_frame.pack(fill=tk.BOTH, expand=True)

        self.log_text = tk.Text(log_frame, height=7, font=("Consolas", 9),
                                state=tk.DISABLED, wrap=tk.WORD,
                                bg="#1e1e1e", fg="#d4d4d4",
                                relief=tk.FLAT, padx=6, pady=4)
        self.log_text.tag_configure("info", foreground="#d4d4d4")
        self.log_text.tag_configure("success", foreground="#69f0ae")
        self.log_text.tag_configure("error", foreground="#ef5350")
        self.log_text.tag_configure("warn", foreground="#ffcc02")
        scrollbar = ttk.Scrollbar(log_frame, orient=tk.VERTICAL,
                                  command=self.log_text.yview)
        self.log_text.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        self.log_text.pack(fill=tk.BOTH, expand=True)

        # --- Bottom status bar ---
        bottom_frame = ttk.Frame(main)
        bottom_frame.pack(fill=tk.X, pady=(4, 0))
        self.admin_lbl = ttk.Label(bottom_frame, font=("Segoe UI", 9, "bold"))
        self.admin_lbl.pack(side=tk.LEFT, padx=(0, 6))
        self.elv_btn = ttk.Button(bottom_frame, text=_("elevate_btn"),
                                  command=self._elevate, style="Accent.TButton")
        self.elv_btn.pack(side=tk.LEFT)
        self.sts = ttk.Label(bottom_frame, text=_("status_ready"),
                             foreground="#888", font=("Segoe UI", 9))
        self.sts.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(10, 0))
        self.url_lbl = ttk.Label(bottom_frame, text="", foreground="#1565c0",
                                 font=("Segoe UI", 9))
        self.url_lbl.pack(side=tk.RIGHT)

        style = ttk.Style()
        style.configure("Accent.TButton", font=("Segoe UI", 10, "bold"))

    def _change_lang(self, lang):
        """Switch UI language and persist preference."""
        save_lang(lang)
        self.root.title(_("app_title"))
        self._rebuild_ui()
        self._update_admin()

    def _update_admin(self):
        """Update the admin status label and elevate button."""
        if is_admin():
            self.admin_lbl.config(text=_("admin_yes"), foreground="green")
            self.elv_btn.config(state=tk.DISABLED)
        else:
            self.admin_lbl.config(text=_("admin_no"), foreground="#c0392b")
            self.elv_btn.config(state=tk.NORMAL)

    def _elevate(self):
        """Ask user and re-launch with admin privileges."""
        if messagebox.askyesno(_("elevate_title"), _("elevate_ask")):
            elevate()

    def _log(self, message, tag="info"):
        """Append a timestamped message to the log text widget."""
        self.log_text.configure(state=tk.NORMAL)
        timestamp = datetime.now().strftime("%H:%M:%S")
        self.log_text.insert(tk.END, f"[{timestamp}] {message}\n", tag)
        self.log_text.see(tk.END)
        self.log_text.configure(state=tk.DISABLED)
        self.root.update_idletasks()

    def _start(self):
        """Start data collection in a background thread."""
        if self.collecting:
            return
        targets = [(n, k, c()) for n, k, c in
                   [("network", "network", NetworkCollector),
                    ("hardware", "hardware", HardwareCollector),
                    ("software", "software", SoftwareCollector),
                    ("system", "system", SystemCollector),
                    ("database", "database", DataCollector),
                    ("db_scripts", "db_scripts", DataCollector),
                    ("c_drive", "c_drive", SystemCollector),
                    ("drivers", "drivers", SystemCollector)]
                   if self.cb_vars[k].get()]
        if not targets:
            messagebox.showinfo(_("elevate_title"), _("no_warning"))
            return
        self.collecting = True
        self.coll_btn.config(state=tk.DISABLED, text=_("collect_btn_active"))
        for cb in self.cb_widgets.values():
            cb.config(state=tk.DISABLED)
        self.data = {}
        if hasattr(self, "cd_sub_cb"):
            self.cd_sub_cb.config(state=tk.DISABLED)
        self.prog.configure(value=0, maximum=100)
        self.prog.pack(fill=tk.X, pady=(0, 8), before=self._cat_frame)
        self.sts.config(text=_("status_collecting"))
        self.url_lbl.config(text="")
        self.log_text.configure(state=tk.NORMAL)
        self.log_text.delete("1.0", tk.END)
        self.log_text.configure(state=tk.DISABLED)
        self._log(_("log_start"), "warn")

        SEC_LABEL_MAP = {"network": _(SEC_ORDER[0][1]), "hardware": _(SEC_ORDER[1][1]),
                         "software": _(SEC_ORDER[2][1]), "system": _(SEC_ORDER[3][1]),
                         "database": _(SEC_ORDER[4][1]), "db_scripts": _(SEC_ORDER[5][1]),
                         "drivers": _(SEC_ORDER[6][1]), "c_drive": _("sec_c_drive")}

        def task():
            pythoncom.CoInitialize()
            total = len(targets)
            try:
                for idx, (n, k, c) in enumerate(targets):
                    label = SEC_LABEL_MAP.get(k, k.upper())
                    self.root.after(0, lambda m=_("log_collecting", label=label): self._log(m))
                    try:
                        if k == "db_scripts":
                            self.data[n] = c.get_db_scripts()
                        elif k == "c_drive":
                            include_files = self.cd_include_var.get()
                            self.data[n] = {"folders": c.get_c_drive_folders(include_files)}
                            hostname = socket.gethostname().replace(" ", "_")
                            safe_host = "".join(c for c in hostname if c.isalnum() or c in "_-.").strip(".")
                            cdrive_fn = f"{safe_host}_Folders_Files.txt" if safe_host else "Folders_Files.txt"
                            SystemCollector.save_c_drive_list(
                                self.data[n]["folders"],
                                os.path.join(os.getcwd(), cdrive_fn))
                        elif k == "drivers":
                            self.data[n] = {"drivers": c.get_drivers()}
                        else:
                            self.data[n] = c.collect()
                        self.root.after(0, lambda m=_("log_done", label=label): self._log(m, "success"))
                    except Exception as e:
                        self.data[n] = {"error": str(e)}
                        self.root.after(0, lambda m=_("log_error", label=label, error=e): self._log(m, "error"))
                    pct = int((idx + 1) / total * 100)
                    self.root.after(0, lambda v=pct: self.prog.configure(value=v))
                self.collect_ready = True
                self.root.after(0, lambda: self._log(_("log_opening"), "warn"))
                self.root.after(0, self._open_browser)
            finally:
                self.root.after(0, lambda: self.coll_btn.config(state=tk.NORMAL, text=_("collect_btn_done")))
                for cb in self.cb_widgets.values():
                    cb.config(state=tk.NORMAL)
                if hasattr(self, "cd_sub_cb"):
                    self.cd_sub_cb.config(state=tk.NORMAL)
                self.root.after(2500, lambda: self.prog.pack_forget())
                self.collecting = False
                pythoncom.CoUninitialize()

        threading.Thread(target=task, daemon=True).start()

    def _start_server(self, html):
        """Start the HTTP server on a free port to serve the report."""
        port = _find_free_port()
        ReportHTTPHandler.config = {
            "html": html,
            "data": self.data,
            "output_dir": os.getcwd(),
            "static_html_fn": self._gen_static_report_html,
            "lang": get_lang(),
        }
        self.server = HTTPServer(("127.0.0.1", port), ReportHTTPHandler)
        t = threading.Thread(target=self.server.serve_forever, daemon=True)
        t.start()
        return port

    def _open_browser(self):
        """Generate report HTML, start server, and open in browser."""
        html = self._gen_report_html()
        port = self._start_server(html)
        url = f"http://127.0.0.1:{port}/"
        webbrowser.open(url)
        self.sts.config(text=_("status_browser"))
        self.url_lbl.config(text=_("status_url", url=url))

    def _gen_report_html(self):
        """Generate interactive HTML report with checkboxes and toolbar."""
        sections = ""
        for key, title_key in SEC_ORDER:
            if key not in self.data:
                continue
            sections += self._build_section_html(key, _(title_key), self.data[key], 0, True)

        fmt_options = "\n".join(
            f'<option value="{_escape(k)}"{' selected' if k == 'HTML (.html)' else ''}>{_escape(k)}</option>'
            for k in REPORTER_MAP
        )

        return f"""<!DOCTYPE html>
<html><head><meta charset="utf-8">
<style>
* {{ margin:0; padding:0; box-sizing:border-box; }}
body {{ font-family:'Segoe UI',Arial,sans-serif; background:#f5f5f5; padding:12px; color:#333; font-size:13px; }}
.toolbar {{
  background:#fff; border:1px solid #ddd; border-radius:6px; padding:10px 14px;
  margin-bottom:10px; display:flex; align-items:center; gap:10px; flex-wrap:wrap;
}}
.toolbar label {{ font-weight:bold; font-size:13px; }}
.toolbar select {{ padding:4px 8px; border:1px solid #ccc; border-radius:4px; font-size:13px; }}
.toolbar button {{
  padding:6px 18px; background:#1565c0; color:#fff; border:none; border-radius:4px;
  font-size:13px; font-weight:bold; cursor:pointer;
}}
.toolbar button:hover {{ background:#0d47a1; }}
.toolbar + .toolbar {{ margin-top:10px; margin-bottom:0; }}
.toolbar button:disabled {{ background:#90caf9; cursor:default; }}
#status {{ font-size:12px; color:#555; margin-left:auto; }}
.section {{ margin-bottom:6px; }}
.section-header{{
  padding:8px 14px; border-radius:5px 5px 0 0; cursor:pointer;
  display:flex; align-items:center; gap:7px;
  color:#fff; font-weight:bold; font-size:13px; user-select:none;
}}
.section-body{{
  padding:5px 6px 5px 20px; background:#fff;
  border:1px solid #e0e0e0; border-top:none; border-radius:0 0 5px 5px;
}}
.data-item{{
  padding:2px 8px; font-size:12px; display:flex; gap:5px;
  line-height:1.6;
}}
.data-item .label{{ font-weight:bold; color:#555; min-width:140px; white-space:nowrap; }}
.data-item .value{{ color:#222; word-break:break-all; }}
.arrow{{ cursor:pointer; font-size:9px; width:14px; text-align:center; flex-shrink:0; }}
.sec-check{{ cursor:pointer; flex-shrink:0; }}
.title{{ flex:1; }}
.data-table{{ width:100%; border-collapse:collapse; margin:4px 0; font-size:11px; }}
.data-table th{{ background:#f0f0f0; padding:4px 8px; text-align:left; font-weight:bold; border:1px solid #ddd; white-space:nowrap; }}
.data-table td{{ padding:3px 8px; border:1px solid #ddd; vertical-align:top; }}
.data-table tr:nth-child(even){{ background:#fafafa; }}
.data-table .row-name{{ font-weight:bold; white-space:nowrap; }}
.data-table .chk-col{{ width:24px; text-align:center; padding:0; }}
.data-table .chk-col input{{ margin:0; cursor:pointer; }}
</style>
</head><body>
<div class="toolbar">
  <label>{_("fmt_label")}</label>
  <select id="fmtSelect">{fmt_options}</select>
  <button class="export-btn" onclick="doExport()">{_("export_btn")}</button>
  <span id="status">{_("status_ready_html")}</span>
</div>
<div id="reportContainer">
{sections}
</div>
<div class="toolbar">
  <label>{_("fmt_label")}</label>
  <select id="fmtSelect2" onchange="document.getElementById('fmtSelect').value=this.value">{fmt_options}</select>
  <button class="export-btn" onclick="doExport()">{_("export_btn")}</button>
</div>
<script>
function toggleSection(path) {{
  var safeId = 'body-' + path.replace(/\\./g,'_').replace(/\\[|\\]/g,'_');
  var body = document.getElementById(safeId);
  if (!body) return;
  var arrow = body.previousElementSibling.querySelector('.arrow');
  if (body.style.display === 'none') {{
    body.style.display = 'block';
    arrow.textContent = '\\u25bc';
  }} else {{
    body.style.display = 'none';
    arrow.textContent = '\\u25b6';
  }}
}}

function propagateCheck(elem) {{
  var checked = elem.checked;
  var path = elem.getAttribute('data-path');
  if (!path) return;
  var safeId = 'body-' + path.replace(/\\./g,'_').replace(/\\[|\\]/g,'_');
  var body = document.getElementById(safeId);
  if (body) {{
    body.querySelectorAll('.sec-check').forEach(function(cb) {{
      cb.checked = checked;
    }});
  }}
}}

function getSelections() {{
  var sel = {{}};
  document.querySelectorAll('.sec-check').forEach(function(cb) {{
    sel[cb.getAttribute('data-path')] = cb.checked;
  }});
  return sel;
}}

function doExport() {{
  var btns = document.querySelectorAll('.export-btn');
  var status = document.getElementById('status');
  btns.forEach(function(b) {{ b.disabled = true; }});
  status.textContent = '{_("status_saving")}';

  var req = {{
    selections: getSelections(),
    format: document.getElementById('fmtSelect').value
  }};

  fetch('/export', {{
    method: 'POST',
    headers: {{'Content-Type': 'application/json'}},
    body: JSON.stringify(req)
  }})
  .then(function(r) {{ return r.json(); }})
  .then(function(data) {{
    if (data.status === 'ok') {{
      status.textContent = '{_("status_saved", file="")}' + data.file;
    }} else {{
      status.textContent = '{_("status_error", msg="")}' + (data.message || '');
    }}
  }})
  .catch(function(err) {{
    status.textContent = '{_("status_error", msg="")}' + err.message;
  }})
  .finally(function() {{
    btns.forEach(function(b) {{ b.disabled = false; }});
  }});
}}
</script>
</body></html>"""

    def _gen_static_report_html(self, data):
        """Generate static HTML report — same full format as interactive, only selected items."""
        sections = ""
        for key, title_key in SEC_ORDER:
            if key not in data:
                continue
            sections += self._build_section_html(key, _(title_key), data[key], 0, True, static=True)
        return f"""<!DOCTYPE html>
<html><head><meta charset="utf-8">
<style>
* {{ margin:0; padding:0; box-sizing:border-box; }}
body {{ font-family:'Segoe UI',Arial,sans-serif; background:#f5f5f5; padding:12px; color:#333; font-size:13px; }}
.section {{ margin-bottom:6px; }}
.section-header{{
  padding:8px 14px; border-radius:5px 5px 0 0; cursor:pointer;
  display:flex; align-items:center; gap:7px;
  color:#fff; font-weight:bold; font-size:13px; user-select:none;
}}
.section-body{{
  padding:5px 6px 5px 20px; background:#fff;
  border:1px solid #e0e0e0; border-top:none; border-radius:0 0 5px 5px;
}}
.data-item{{
  padding:2px 8px; font-size:12px; display:flex; gap:5px;
  line-height:1.6;
}}
.data-item .label{{ font-weight:bold; color:#555; min-width:140px; white-space:nowrap; }}
.data-item .value{{ color:#222; word-break:break-all; }}
.arrow{{ cursor:pointer; font-size:9px; width:14px; text-align:center; flex-shrink:0; }}
.title{{ flex:1; }}
.data-table{{ width:100%; border-collapse:collapse; margin:4px 0; font-size:11px; }}
.data-table th{{ background:#f0f0f0; padding:4px 8px; text-align:left; font-weight:bold; border:1px solid #ddd; white-space:nowrap; }}
.data-table td{{ padding:3px 8px; border:1px solid #ddd; vertical-align:top; }}
.data-table tr:nth-child(even){{ background:#fafafa; }}
.data-table .row-name{{ font-weight:bold; white-space:nowrap; }}
</style>
</head><body>
<script>
function toggleSection(path) {{
  var safeId = 'body-' + path.replace(/\\./g,'_').replace(/\\[|\\]/g,'_');
  var body = document.getElementById(safeId);
  if (!body) return;
  var header = body.previousElementSibling;
  var arrow = header ? header.querySelector('.arrow') : null;
  if (body.style.display === 'none') {{
    body.style.display = 'block';
    if (arrow) arrow.textContent = '\\u25bc';
  }} else {{
    body.style.display = 'none';
    if (arrow) arrow.textContent = '\\u25b6';
  }}
}}
</script>
<div id="reportContainer">
{sections}
</div>
</body></html>"""

    def _build_section_html(self, path, title, data, depth, is_root, static=False):
        """Build a collapsible HTML section with header and children."""
        root_key = path.split(".")[0].split("[")[0]
        color = ROOT_COLORS.get(root_key, "#555") if is_root else SUB_COLORS.get(root_key, "#888")
        safe_id = path.replace(".", "_").replace("[", "_").replace("]", "_")
        children = self._build_children_html(path, data, depth, static)
        if static:
            return f"""<div class="section" data-path="{_escape(path)}">
<div class="section-header" style="background:{color};" onclick="toggleSection('{_escape(path)}')">
<span class="arrow">\u25bc</span>
<span class="title">{_escape(title)}</span>
</div>
<div class="section-body" id="body-{safe_id}">
{children}
</div>
</div>
"""
        return f"""<div class="section" data-path="{_escape(path)}">
<div class="section-header" style="background:{color};">
<span class="arrow" onclick="toggleSection('{_escape(path)}')">\u25bc</span>
<input type="checkbox" class="sec-check" data-path="{_escape(path)}" checked onchange="propagateCheck(this)">
<span class="title">{_escape(title)}</span>
</div>
<div class="section-body" id="body-{safe_id}">
{children}
</div>
</div>
"""

    def _build_children_html(self, path, data, depth, static=False):
        """Build HTML for children, delegating to specialized table builders."""
        if path.endswith((".startup_programs", ".windows_features", ".registry_installed_programs",
                          ".connections", ".disks", ".gpu", ".users", ".tables",
                          ".views", ".procedures", ".items", ".scripts",
                          ".drivers")) and isinstance(data, list):
            return self._build_checkable_list_table(path, data, depth, static)
        if path.endswith(".interfaces") and isinstance(data, list):
            return self._build_interfaces_table(path, data, depth, static)
        if path.endswith((".io_counters", ".environment")) and isinstance(data, dict):
            return self._build_dict_table(path, data, depth, static)
        if path in ("hardware.cpu", "hardware.memory", "hardware.motherboard",
                    "system.os", "system.user", "system.timezone", "system.uptime",
                    "system.license", "system.activation") and isinstance(data, dict):
            return self._build_single_row_table(path, data, depth)

        if isinstance(data, dict):
            html = ""
            for k, v in data.items():
                sp = f"{path}.{k}"
                lbl = k.replace("_", " ").title()
                if isinstance(v, (dict, list)):
                    html += self._build_section_html(sp, lbl, v, depth + 1, False, static)
                else:
                    html += f"""<div class="data-item"><span class="label">{_escape(lbl)}:</span><span class="value">{_escape(str(v))}</span></div>
"""
            return html
        elif isinstance(data, list):
            html = ""
            for i, item in enumerate(data):
                sp = f"{path}[{i}]"
                if isinstance(item, dict):
                    nm = str(item.get("name", item.get("Name", f"#{i + 1}")))
                    inner = ""
                    for ik, iv in item.items():
                        if ik.lower() in ("name",):
                            continue
                        if isinstance(iv, (dict, list)):
                            inner += self._build_section_html(f"{sp}.{ik}", ik.replace("_"," ").title(), iv, depth + 1, False, static)
                        else:
                            inner += f"""<div class="data-item"><span class="label">{_escape(ik.replace('_',' ').title())}:</span><span class="value">{_escape(str(iv))}</span></div>
"""
                    root_key = path.split(".")[0].split("[")[0]
                    sub_color = SUB_COLORS.get(root_key, "#888")
                    safe_id = sp.replace(".", "_").replace("[", "_").replace("]", "_")
                    if static:
                        html += f"""<div class="section" data-path="{_escape(sp)}">
<div class="section-header" style="background:{sub_color};" onclick="toggleSection('{_escape(sp)}')">
<span class="arrow">\u25bc</span>
<span class="title">{_escape(nm)}</span>
</div>
<div class="section-body" id="body-{safe_id}">
{inner}
</div>
</div>
"""
                    else:
                        html += f"""<div class="section" data-path="{_escape(sp)}">
<div class="section-header" style="background:{sub_color};">
<span class="arrow" onclick="toggleSection('{_escape(sp)}')">\u25bc</span>
<input type="checkbox" class="sec-check" data-path="{_escape(sp)}" checked onchange="propagateCheck(this)">
<span class="title">{_escape(nm)}</span>
</div>
<div class="section-body" id="body-{safe_id}">
{inner}
</div>
</div>
"""
                else:
                    html += f"""<div class="data-item"><span class="value">{_escape(str(item))}</span></div>
"""
            return html
        return ""

    def _build_dict_table(self, path, data, depth, static=False):
        """Build an HTML table from a dict with optional checkboxes."""
        if not data:
            return ""
        has_subkeys = any(isinstance(v, dict) for v in data.values())
        html = '<table class="data-table"><thead><tr>'
        if not static:
            html += '<th class="chk-col"></th>'
        if has_subkeys:
            all_keys = set()
            for item in data.values():
                if isinstance(item, dict):
                    all_keys.update(item.keys())
            all_keys = sorted(all_keys)
            html += '<th>Name</th>'
            for k in all_keys:
                html += f'<th>{_escape(k.replace("_"," ").title())}</th>'
            html += '</tr></thead><tbody>'
            for name, item in data.items():
                if not isinstance(item, dict):
                    continue
                html += '<tr>'
                if not static:
                    sp = f"{path}.{name}"
                    html += f'<td class="chk-col"><input type="checkbox" class="sec-check" data-path="{_escape(sp)}" checked onchange="propagateCheck(this)"></td>'
                html += f'<td class="row-name">{_escape(name)}</td>'
                for k in all_keys:
                    html += f'<td>{_escape(str(item.get(k, "")))}</td>'
                html += '</tr>'
        else:
            html += '<th>Name</th><th>Value</th>'
            html += '</tr></thead><tbody>'
            for name, value in data.items():
                html += '<tr>'
                if not static:
                    sp = f"{path}.{name}"
                    html += f'<td class="chk-col"><input type="checkbox" class="sec-check" data-path="{_escape(sp)}" checked onchange="propagateCheck(this)"></td>'
                html += f'<td class="row-name">{_escape(name)}</td>'
                html += f'<td>{_escape(str(value))}</td>'
                html += '</tr>'
        html += '</tbody></table>'
        return html

    def _build_checkable_list_table(self, path, data, depth, static=False):
        """Build an HTML table from a list of dicts with checkboxes."""
        if not data:
            return ""
        all_keys = []
        seen = set()
        for item in data:
            if isinstance(item, dict):
                for k in item:
                    if k.lower() not in seen:
                        seen.add(k.lower())
                        all_keys.append(k)
        html = '<table class="data-table"><thead><tr>'
        if not static:
            html += '<th class="chk-col"></th>'
        for k in all_keys:
            html += f'<th>{_escape(k.replace("_"," ").title())}</th>'
        html += '</tr></thead><tbody>'
        for i, item in enumerate(data):
            if not isinstance(item, dict):
                continue
            html += '<tr>'
            if not static:
                sp = f"{path}[{i}]"
                html += f'<td class="chk-col"><input type="checkbox" class="sec-check" data-path="{_escape(sp)}" checked onchange="propagateCheck(this)"></td>'
            for k in all_keys:
                html += f'<td>{_escape(str(item.get(k, "")))}</td>'
            html += '</tr>'
        html += '</tbody></table>'
        return html

    def _build_single_row_table(self, path, data, depth):
        """Build an HTML table with a single data row."""
        if not isinstance(data, dict) or not data:
            return ""
        html = '<table class="data-table"><thead><tr>'
        for k in data:
            html += f'<th>{_escape(k.replace("_"," ").title())}</th>'
        html += '</tr></thead><tbody><tr>'
        for v in data.values():
            html += f'<td>{_escape(str(v))}</td>'
        html += '</tr></tbody></table>'
        return html

    def _build_interfaces_table(self, path, data, depth, static=False):
        """Build an HTML table for network interfaces with MAC/IP columns."""
        if not data:
            return ""
        html = '<table class="data-table"><thead><tr>'
        if not static:
            html += '<th class="chk-col"></th>'
        html += '<th>Name</th><th>MAC</th><th>IP Address</th><th>Subnet Mask</th><th>Description</th></tr></thead><tbody>'
        for i, iface in enumerate(data):
            if not isinstance(iface, dict):
                continue
            name = iface.get("name", "")
            desc = iface.get("description", "")
            mac = ""
            ipv4 = ""
            subnet = ""
            for addr in iface.get("addresses", []):
                fam = str(addr.get("family", ""))
                if fam in ("-1", "6"):
                    mac = addr.get("address", "")
                elif fam == "2":
                    ipv4 = addr.get("address", "")
                    subnet = addr.get("netmask", "")
            html += '<tr>'
            if not static:
                sp = f"{path}[{i}]"
                html += f'<td class="chk-col"><input type="checkbox" class="sec-check" data-path="{_escape(sp)}" checked onchange="propagateCheck(this)"></td>'
            html += f'<td class="row-name">{_escape(name)}</td><td>{_escape(mac)}</td><td>{_escape(ipv4)}</td><td>{_escape(subnet)}</td><td>{_escape(desc)}</td></tr>'
        html += '</tbody></table>'
        return html

    def run(self):
        """Start the Tkinter event loop."""
        self.root.mainloop()
