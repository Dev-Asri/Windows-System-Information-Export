# Windows System Information Export

Windows sistemlerinden donanım, yazılım, ağ, işletim sistemi bilgileri, SQL veritabanı script'leri ve sürücü bilgilerini toplayıp **HTML, PDF, Excel, JSON, TXT** formatlarında raporlayan bir araç.

Collects hardware, software, network, OS, SQL database scripts, and driver info from Windows systems and exports to **HTML, PDF, Excel, JSON, TXT** formats.

## Özellikler / Features

- **Donanım** — CPU, RAM, Disk, GPU, Anakart / _CPU, RAM, Disk, GPU, Motherboard_
- **Yazılım** — Kurulu programlar, başlangıç programları, Windows özellikleri / _Installed programs, startup items, Windows features_
- **Ağ** — Arayüzler, IP/MAC, bağlantılar, I/O istatistikleri / _Interfaces, IP/MAC, connections, I/O stats_
- **Sistem** — OS sürümü, lisans, aktivasyon, kullanıcılar, saat dilimi / _OS version, license, activation, users, timezone_
- **Veritabanı** — SQL Server örnekleri, veritabanları / _SQL Server instances, databases_
- **DB Script** — CREATE TABLE/VIEW/PROCEDURE script'leri / _CREATE TABLE/VIEW/PROCEDURE scripts_
- **C: Klasörler** — C:\ standart dışı klasör/liste / _C:\ non-standard folders listing_
- **Sürücüler** — Tüm imzalı sürücü listesi / _All signed driver list_
- **Etkileşimli HTML** — Tarayıcıda açılır, seç/export yapılır / _Opens in browser, select & export_

## Gereksinimler / Requirements

- Windows 10/11 (x64)
- Python 3.10+
- SQL Server (opsiyonel / _optional_ — sadece DB/DB Script için / _for DB/DB Script only_)

## Kurulum / Installation

```bash
git clone https://github.com/asriakdeniz/windows-sysinfo-tool.git
cd windows-sysinfo-tool
pip install -r requirements.txt
```

## Kullanım / Usage

### GUI (Önerilen / _Recommended_)

```bash
python run.py
```

### CLI

```bash
python -m windows_sysinfo --help
python -m windows_sysinfo -f json
python -m windows_sysinfo -f pdf -o rapor.pdf
```

### EXE (önceden derlenmiş / _pre-built_)

`dist/WindowsSystemInformationExport.exe` — tek dosya, hiçbir bağımlılık gerekmez.

## Proje Yapısı / Project Structure

```
├── windows_sysinfo/          # Ana paket
│   ├── __init__.py
│   ├── __main__.py
│   ├── main.py               # CLI giriş noktası
│   ├── gui.py                # Tkinter grafik arayüz + HTTP sunucu
│   ├── admin.py              # Admin yetki yönetimi
│   ├── translations.py       # Dil desteği (TR/EN)
│   ├── app.ico               # Program ikonu
│   ├── collectors/           # Bilgi toplama modülleri
│   │   ├── network.py
│   │   ├── hardware.py
│   │   ├── software.py
│   │   ├── system.py
│   │   └── database.py
│   └── reporters/            # Raporlama modülleri
│       ├── json_reporter.py
│       ├── html_reporter.py
│       ├── text_reporter.py
│       ├── pdf_reporter.py
│       └── excel_reporter.py
├── tests/                    # Birim testleri
├── run.py                    # Başlatma betiği
├── requirements.txt
├── pyproject.toml
├── SysInfo.bat
├── README.md
├── LICENSE
└── .gitignore
```

## Test

```bash
pytest tests/ -v
```

## Lisans / License

MIT — Detaylar için [`LICENSE`](LICENSE) dosyasına bakın.
 
---

**Hazırlayan / Prepared by:** Asri Akdeniz — www.asriakdeniz.com — asriakdeniz@gmail.com - www.asriakdeniz.com
