from setuptools import setup, find_packages

setup(
    name="windows-sysinfo-tool",
    version="1.0.0",
    description="Windows sistem bilgisi toplama ve raporlama aracı",
    author="Asri Akdeniz",
    author_email="asriakdeniz@gmail.com",
    packages=find_packages(include=["windows_sysinfo", "windows_sysinfo.*"]),
    include_package_data=True,
    python_requires=">=3.10",
    install_requires=[
        "pywin32>=305",
        "wmi>=1.5.1",
        "psutil>=5.9.0",
        "fpdf2>=2.7.0",
        "openpyxl>=3.1.0",
        "python-docx>=1.0.0",
        "beautifulsoup4>=4.12.0",
    ],
    entry_points={
        "console_scripts": [
            "sysinfo=windows_sysinfo:entry_point",
        ],
    },
    classifiers=[
        "Development Status :: 4 - Beta",
        "Intended Audience :: System Administrators",
        "License :: OSI Approved :: MIT License",
        "Operating System :: Microsoft :: Windows",
        "Programming Language :: Python :: 3",
        "Topic :: System :: Systems Administration",
    ],
)
