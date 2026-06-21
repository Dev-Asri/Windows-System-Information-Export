"""Language support for Windows System Information Export."""
import json
import os

_LANG = "tr"

_STRINGS = {
    "tr": {
        "app_title": "Windows System Information Export",
        "collect_btn": "\u25b6 Bilgi Topla",
        "collect_btn_active": "\u23f3 Toplan\u0131yor...",
        "collect_btn_done": "\u25b6 Bilgi Topla",
        "categories": "Toplanacak Kategoriler",
        "category_network": "A\u011e",
        "category_hardware": "Donan\u0131m",
        "category_software": "Yaz\u0131l\u0131m",
        "category_system": "Sistem",
        "category_database": "Veritaban\u0131",
        "category_db_scripts": "DB Script",
        "category_c_drive": "C: Klas\u00f6rler",
        "c_drive_include_files": "Dosyalar Dahil",
        "category_drivers": "S\u00fcr\u00fcc\u00fcler",
        "about_text": "Haz\u0131rlayan: Asri Akdeniz\nWeb: www.asriakdeniz.com\nE-posta: asriakdeniz@gmail.com",
        "status_ready": "'Bilgi Topla' butonuna bas\u0131n.",
        "status_collecting": "Bilgiler toplan\u0131yor...",
        "status_browser": "\u2713 Rapor taray\u0131c\u0131da a\u00e7\u0131ld\u0131.",
        "status_url": "Adres: {url}  (Kapatmak i\u00e7in pencereyi kapat\u0131n)",
        "status_warning": "En az bir kategori se\u00e7melisiniz.",
        "log_start": "Koleksiyon ba\u015flat\u0131ld\u0131...",
        "log_collecting": "{label} bilgileri toplan\u0131yor...",
        "log_done": "\u2705 {label} tamamland\u0131.",
        "log_error": "\u274c {label} hatas\u0131: {error}",
        "log_opening": "Rapor taray\u0131c\u0131da a\u00e7\u0131l\u0131yor...",
        "elevate_btn": "\u26a1 Admin Yetkisi Al",
        "elevate_ask": "Admin yetkisi gerekiyor. Program yeniden ba\u015flat\u0131lacak.\nDevam edilsin mi?",
        "elevate_title": "Yetki Y\u00fckseltme",
        "admin_yes": "\u2713 Admin",
        "admin_no": "Kullan\u0131c\u0131",
        "log_label": "\u0130\u015flem G\u00fcnl\u00fc\u011f\u00fc",
        "sec_network": "A\u011e",
        "sec_hardware": "DONANIM",
        "sec_software": "YAZILIM",
        "sec_system": "S\u0130STEM",
        "sec_database": "VER\u0130TABANI",
        "sec_db_scripts": "DB SCR\u0130PT",
        "sec_c_drive": "C: S\u00dcR\u00dcC\u00dc",
        "sec_drivers": "S\u00dcR\u00dcC\u00dcLER",
        "fmt_label": "Rapor Format\u0131:",
        "export_btn": "Rapor Kaydet",
        "status_ready_html": "Haz\u0131r.",
        "status_saving": "Rapor olu\u015fturuluyor...",
        "status_saved": "\u2713 Kaydedildi: {file}",
        "status_error": "\u2717 Hata: {msg}",
        "report_title": "Windows System Information Export",
        "report_footer": "Windows System Information Export",
        "lang_label": "Dil:",
        "no_warning": "En az bir kategori se\u00e7melisiniz.",
    },
    "en": {
        "app_title": "Windows System Information Export",
        "collect_btn": "\u25b6 Collect Info",
        "collect_btn_active": "\u23f3 Collecting...",
        "collect_btn_done": "\u25b6 Collect Info",
        "categories": "Categories to Collect",
        "category_network": "Network",
        "category_hardware": "Hardware",
        "category_software": "Software",
        "category_system": "System",
        "category_database": "Database",
        "category_db_scripts": "DB Scripts",
        "category_c_drive": "C: Folders",
        "c_drive_include_files": "Include Files",
        "category_drivers": "Drivers",
        "about_text": "Prepared by: Asri Akdeniz\nWeb: www.asriakdeniz.com\nEmail: asriakdeniz@gmail.com",
        "status_ready": "Click 'Collect Info' to start.",
        "status_collecting": "Collecting information...",
        "status_browser": "\u2713 Report opened in browser.",
        "status_url": "URL: {url}  (Close window to stop)",
        "status_warning": "Select at least one category.",
        "log_start": "Collection started...",
        "log_collecting": "Collecting {label}...",
        "log_done": "\u2705 {label} completed.",
        "log_error": "\u274c {label} error: {error}",
        "log_opening": "Opening report in browser...",
        "elevate_btn": "\u26a1 Get Admin Access",
        "elevate_ask": "Admin access is required. The program will restart.\nContinue?",
        "elevate_title": "Elevate Privileges",
        "admin_yes": "\u2713 Admin",
        "admin_no": "User",
        "log_label": "Activity Log",
        "sec_network": "NETWORK",
        "sec_hardware": "HARDWARE",
        "sec_software": "SOFTWARE",
        "sec_system": "SYSTEM",
        "sec_database": "DATABASE",
        "sec_db_scripts": "DB SCRIPTS",
        "sec_c_drive": "C: DRIVE",
        "sec_drivers": "DRIVERS",
        "fmt_label": "Report Format:",
        "export_btn": "Save Report",
        "status_ready_html": "Ready.",
        "status_saving": "Generating report...",
        "status_saved": "\u2713 Saved: {file}",
        "status_error": "\u2717 Error: {msg}",
        "report_title": "Windows System Information Export",
        "report_footer": "Windows System Information Export",
        "lang_label": "Language:",
        "no_warning": "You must select at least one category.",
    },
}


def get_data_dir():
    """Return the application data directory, creating it if needed."""
    base = os.environ.get("APPDATA", os.path.expanduser("~"))
    d = os.path.join(base, "WindowsSystemInfoExport")
    os.makedirs(d, exist_ok=True)
    return d


def load_lang():
    """Load saved language preference, defaulting to Turkish."""
    global _LANG
    try:
        p = os.path.join(get_data_dir(), "lang.json")
        if os.path.isfile(p):
            with open(p, encoding="utf-8") as f:
                _LANG = json.load(f).get("lang", "tr")
    except Exception:
        pass
    if _LANG not in _STRINGS:
        _LANG = "tr"


def save_lang(lang):
    """Persist language preference."""
    global _LANG
    _LANG = lang
    try:
        p = os.path.join(get_data_dir(), "lang.json")
        with open(p, "w", encoding="utf-8") as f:
            json.dump({"lang": lang}, f)
    except Exception:
        pass


def set_lang(lang):
    """Set current language without saving."""
    global _LANG
    if lang in _STRINGS:
        _LANG = lang


def get_lang():
    """Return the current language code."""
    return _LANG


def _(key, **kwargs):
    """Translate a key with optional format arguments."""
    lang_table = _STRINGS.get(_LANG, _STRINGS["tr"])
    val = lang_table.get(key, _STRINGS["tr"].get(key, key))
    if kwargs:
        try:
            val = val.format(**kwargs)
        except KeyError:
            pass
    return val


LANGUAGES = [("tr", "T\u00fcrk\u00e7e"), ("en", "English")]
