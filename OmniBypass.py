#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
OmniBypass v1.3 - Fast Race Public Release
Created & Maintained by: @natlui (https://t.me/natlui)
Serverless Anti-Censorship Suite for Windows

What's New in v1.3:
- Parallel Race Connection Engine (tests installed engines simultaneously; first verified HTTPS wins in ~4-10s!)
- Standalone Psiphon Core (psiphon-tunnel-core.exe) support (independent of WARP/Cloudflare!)
- Automatic Free Local Port Allocation (zero conflicts with port 10808 / v2rayN / Proxifier)
- Native .jsonc support + auto port patch (11777 -> 11667) for MITM-DomainFronting v29+
- Live Per-Engine Attempt Diagnostics right inside the Dashboard
- Folder Auto-Importer (import all cores + psiphon.config from any folder in 1 click)
- 100% Python Standard Library (Zero pip dependencies required).
"""

import atexit
import concurrent.futures
import ctypes
import ipaddress
import json
import os
import random
import re
import shutil
import socket
import ssl
import subprocess
import sys
import tarfile
import threading
import time
import urllib.error
import urllib.request
import webbrowser
import zipfile
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, scrolledtext, ttk

try:
    import winreg
    IS_WINDOWS = True
except ImportError:
    IS_WINDOWS = False

APP_NAME = "OmniBypass"
APP_VERSION = "1.3.0"
AUTHOR_HANDLE = "@natlui"
AUTHOR_URL = "https://t.me/natlui"

# PyInstaller (--onefile / --onedir) compatible base directory
if getattr(sys, "frozen", False):
    BASE_DIR = Path(sys.executable).resolve().parent
else:
    BASE_DIR = Path(__file__).resolve().parent

CORES_DIR = BASE_DIR / "cores"
DATA_DIR = BASE_DIR / "data"
SETTINGS_FILE = DATA_DIR / "settings.json"
PROXY_LOCK_FILE = DATA_DIR / "proxy_active.lock"
PROXY_BACKUP_FILE = DATA_DIR / "proxy_backup.json"

CORES_DIR.mkdir(exist_ok=True)
(CORES_DIR / "xray").mkdir(exist_ok=True)
(CORES_DIR / "tor").mkdir(exist_ok=True)
(CORES_DIR / "psiphon").mkdir(exist_ok=True)
DATA_DIR.mkdir(exist_ok=True)

CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)

# Sharp Solid Cyberpunk Blue Palette
THEME = {
    "BG": "#060b14",
    "CARD": "#0c1526",
    "SURFACE": "#111f38",
    "INPUT": "#0f1c33",
    "FG": "#e6f1ff",
    "MUTED": "#7b93b8",
    "CYAN": "#00c8ff",
    "BLUE_BTN": "#0077cc",
    "BLUE_ACT": "#0095ff",
    "GREEN": "#00d27a",
    "YELLOW": "#facc15",
    "RED": "#e11d48",
}

WARP_CIDRS = [
    "162.159.192.0/24",
    "162.159.193.0/24",
    "162.159.195.0/24",
    "188.114.96.0/24",
    "188.114.97.0/24",
    "188.114.98.0/24",
    "188.114.99.0/24",
]
WARP_PORTS = [
    2408, 500, 1701, 4500, 854, 859, 864, 878, 880, 890, 891, 894,
    903, 908, 928, 934, 939, 942, 943, 945, 946, 955, 968, 987,
    1002, 1010, 1014, 1018, 1070, 1074, 1180, 1387, 1843, 2371,
    2506, 3138, 3476, 3581, 3854, 4177, 4198, 4233, 5279, 5956,
    7103, 7152, 7156, 7281, 7559, 8319, 8742, 8854, 8886,
]

CDN_FRONTING_CIDRS = [
    "151.101.0.0/24",
    "151.101.1.0/24",
    "151.101.65.0/24",
    "151.101.129.0/24",
    "151.101.193.0/24",
    "146.75.32.0/24",
]

DEFAULT_SNOWFLAKE_BRIDGE = (
    "Bridge snowflake 192.0.2.3:80 2B280B23E1107BB62ABFC40DDCC8824814F80A72 "
    "fingerprint=2B280B23E1107BB62ABFC40DDCC8824814F80A72 "
    "url=https://1098762253.rsc.cdn77.org/ "
    "fronts=www.cdn77.com,www.phpmyadmin.net "
    "ice=stun:stun.l.google.com:19302,stun:stun.antisip.com:3478,"
    "stun:stun.bluesip.net:3478,stun:stun.dus.net:3478,"
    "stun:stun.epygi.com:3478,stun:stun.sonetel.com:3478,"
    "stun:stun.uls.co.za:3478,stun:stun.voipgate.com:3478,"
    "stun:stun.voys.nl:3478 "
    "utls-imitate=hellorandomizedalpn"
)

DEFAULT_SETTINGS = {
    "engine": "AUTO_RACE",
    "auto_sys_proxy": True,
    "watchdog_enabled": True,
    "warp_endpoint": "",
    "psiphon_country": "AUTO",
    "mitm_config_path": str(DATA_DIR / "MITM_Config_Ready.json"),
    "snowflake_bridge": DEFAULT_SNOWFLAKE_BRIDGE,
    "scan_count": 120,
    "scan_threads": 25,
    "scan_sni": "www.reddit.com",
    "skip_prelaunch_downloader": False,
    "dl_proxy": "",
}


# =====================================================================
# Low-level Network & JSONC Helpers
# =====================================================================
def find_free_port(preferred: int = 0) -> int:
    """Returns preferred port if free on 127.0.0.1, otherwise allocates an OS free port."""
    if preferred:
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                s.bind(("127.0.0.1", preferred))
                return preferred
        except OSError:
            pass
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def is_local_port_open(port: int, timeout: float = 0.25) -> bool:
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=timeout):
            return True
    except OSError:
        return False


def strip_jsonc_comments(text: str) -> str:
    """Safely strips // and /* */ comments from .jsonc while preserving strings like https://."""
    pattern = re.compile(
        r'"(?:\\.|[^"\\])*"|//[^\r\n]*|/\*[\s\S]*?\*/',
        re.MULTILINE,
    )

    def _repl(match):
        tok = match.group(0)
        if tok.startswith('"'):
            return tok
        return ""

    cleaned = pattern.sub(_repl, text)
    # Remove trailing commas before } or ]
    cleaned = re.sub(r",(\s*[}\]])", r"\1", cleaned)
    return cleaned


def acquire_single_instance():
    if not IS_WINDOWS:
        return True
    try:
        mutex = ctypes.windll.kernel32.CreateMutexW(
            None, False, "Global\\OmniBypass_SingleInstance_Mutex_v13"
        )
        if ctypes.windll.kernel32.GetLastError() == 183:
            return False
        return mutex
    except Exception:
        return True


def apply_cyber_styles():
    style = ttk.Style()
    try:
        style.theme_use("clam")
    except Exception:
        pass

    style.configure(".", background=THEME["BG"], foreground=THEME["FG"], font=("Segoe UI", 10))
    style.configure("TFrame", background=THEME["BG"])
    style.configure("Card.TFrame", background=THEME["CARD"], relief="flat")
    style.configure("TLabel", background=THEME["BG"], foreground=THEME["FG"])
    style.configure("Card.TLabel", background=THEME["CARD"], foreground=THEME["FG"])
    style.configure(
        "Header.TLabel",
        background=THEME["BG"],
        foreground=THEME["CYAN"],
        font=("Segoe UI", 14, "bold"),
    )
    style.configure(
        "TEntry",
        fieldbackground=THEME["INPUT"],
        foreground=THEME["FG"],
        insertcolor=THEME["CYAN"],
        borderwidth=1,
    )
    style.configure(
        "TCombobox",
        fieldbackground=THEME["INPUT"],
        background=THEME["SURFACE"],
        foreground=THEME["FG"],
        arrowcolor=THEME["CYAN"],
        borderwidth=1,
    )
    style.map(
        "TCombobox",
        fieldbackground=[("readonly", THEME["INPUT"])],
        foreground=[("readonly", THEME["FG"])],
        selectbackground=[("readonly", THEME["BLUE_BTN"])],
        selectforeground=[("readonly", "#ffffff")],
    )
    style.configure("TNotebook", background=THEME["BG"], borderwidth=0)
    style.configure(
        "TNotebook.Tab",
        background=THEME["CARD"],
        foreground=THEME["MUTED"],
        padding=(14, 8),
        borderwidth=0,
    )
    style.map(
        "TNotebook.Tab",
        background=[("selected", THEME["BLUE_BTN"])],
        foreground=[("selected", "#ffffff")],
    )
    style.configure(
        "Treeview",
        background=THEME["CARD"],
        foreground=THEME["FG"],
        fieldbackground=THEME["CARD"],
        rowheight=25,
        borderwidth=0,
    )
    style.configure(
        "Treeview.Heading",
        background=THEME["SURFACE"],
        foreground=THEME["CYAN"],
        font=("Segoe UI", 9, "bold"),
        relief="flat",
    )
    style.configure(
        "Accent.TButton",
        background=THEME["BLUE_BTN"],
        foreground="#ffffff",
        font=("Segoe UI", 10, "bold"),
        padding=(12, 8),
        borderwidth=0,
        relief="flat",
    )
    style.map("Accent.TButton", background=[("active", THEME["BLUE_ACT"])])
    style.configure(
        "Success.TButton",
        background="#0e7a52",
        foreground="#ffffff",
        font=("Segoe UI", 9, "bold"),
        padding=(10, 7),
        borderwidth=0,
        relief="flat",
    )
    style.map("Success.TButton", background=[("active", "#109866")])
    style.configure(
        "Danger.TButton",
        background=THEME["RED"],
        foreground="#ffffff",
        font=("Segoe UI", 10, "bold"),
        padding=(12, 8),
        borderwidth=0,
        relief="flat",
    )
    style.map("Danger.TButton", background=[("active", "#be123c")])
    style.configure(
        "Cyber.Horizontal.TProgressbar",
        troughcolor=THEME["CARD"],
        background=THEME["CYAN"],
        borderwidth=0,
        thickness=5,
    )


# =====================================================================
# Settings Persistence
# =====================================================================
class SettingsManager:
    @staticmethod
    def load() -> dict:
        data = dict(DEFAULT_SETTINGS)
        if SETTINGS_FILE.exists():
            try:
                loaded = json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
                if isinstance(loaded, dict):
                    # Migrate old AUTO_SMART -> AUTO_RACE
                    if loaded.get("engine") == "AUTO_SMART":
                        loaded["engine"] = "AUTO_RACE"
                    data.update(loaded)
            except Exception:
                pass
        return data

    @staticmethod
    def save(data: dict):
        try:
            SETTINGS_FILE.write_text(
                json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8"
            )
        except Exception:
            pass


# =====================================================================
# Windows System Proxy Manager (with Backup & Crash Recovery)
# =====================================================================
class WindowsProxyManager:
    REG_PATH = r"Software\Microsoft\Windows\CurrentVersion\Internet Settings"
    BYPASS_LIST = "localhost;127.*;10.*;172.16.*;172.31.*;192.168.*;<local>"

    def __init__(self):
        self.active = False

    def _refresh_wininet(self):
        if not IS_WINDOWS:
            return
        try:
            wininet = ctypes.windll.Wininet
            wininet.InternetSetOptionW(0, 39, 0, 0)
            wininet.InternetSetOptionW(0, 37, 0, 0)
        except Exception:
            pass

    @classmethod
    def read_current_proxy(cls):
        if not IS_WINDOWS:
            return {"enable": 0, "server": ""}
        res = {"enable": 0, "server": ""}
        try:
            with winreg.OpenKey(
                winreg.HKEY_CURRENT_USER, cls.REG_PATH, 0, winreg.KEY_READ
            ) as key:
                try:
                    res["enable"] = int(winreg.QueryValueEx(key, "ProxyEnable")[0])
                except FileNotFoundError:
                    pass
                try:
                    res["server"] = str(winreg.QueryValueEx(key, "ProxyServer")[0])
                except FileNotFoundError:
                    pass
        except Exception:
            pass
        return res

    def recover_from_crash_if_needed(self) -> bool:
        if PROXY_LOCK_FILE.exists():
            self.disable_proxy()
            return True
        return False

    def enable_proxy(self, host: str, port: int) -> bool:
        if not IS_WINDOWS:
            return False
        try:
            if not PROXY_LOCK_FILE.exists():
                backup = self.read_current_proxy()
                PROXY_BACKUP_FILE.write_text(json.dumps(backup), encoding="utf-8")

            proxy_addr = f"{host}:{port}"
            with winreg.OpenKey(
                winreg.HKEY_CURRENT_USER, self.REG_PATH, 0, winreg.KEY_SET_VALUE
            ) as key:
                winreg.SetValueEx(key, "ProxyEnable", 0, winreg.REG_DWORD, 1)
                winreg.SetValueEx(key, "ProxyServer", 0, winreg.REG_SZ, proxy_addr)
                winreg.SetValueEx(
                    key, "ProxyOverride", 0, winreg.REG_SZ, self.BYPASS_LIST
                )
            self._refresh_wininet()
            PROXY_LOCK_FILE.write_text(proxy_addr, encoding="utf-8")
            self.active = True
            return True
        except Exception:
            return False

    def disable_proxy(self, force_clear: bool = False) -> bool:
        if not IS_WINDOWS:
            return False
        try:
            restore_enable = 0
            restore_server = None
            if not force_clear and PROXY_BACKUP_FILE.exists():
                try:
                    bk = json.loads(PROXY_BACKUP_FILE.read_text(encoding="utf-8"))
                    if (
                        bk.get("enable") == 1
                        and bk.get("server")
                        and not str(bk["server"]).startswith("127.0.0.1:")
                    ):
                        restore_enable = 1
                        restore_server = bk["server"]
                except Exception:
                    pass

            with winreg.OpenKey(
                winreg.HKEY_CURRENT_USER, self.REG_PATH, 0, winreg.KEY_SET_VALUE
            ) as key:
                winreg.SetValueEx(
                    key, "ProxyEnable", 0, winreg.REG_DWORD, restore_enable
                )
                if restore_server is not None:
                    winreg.SetValueEx(
                        key, "ProxyServer", 0, winreg.REG_SZ, restore_server
                    )
            self._refresh_wininet()
            PROXY_LOCK_FILE.unlink(missing_ok=True)
            PROXY_BACKUP_FILE.unlink(missing_ok=True)
            self.active = False
            return True
        except Exception:
            return False


# =====================================================================
# CA Certificate Manager (MITM + Domain Fronting)
# =====================================================================
class CertManager:
    @staticmethod
    def generate_and_install_ca(xray_path: Path, log_cb):
        if not xray_path.exists():
            raise FileNotFoundError(
                f"فایل xray.exe در مسیر {xray_path} پیدا نشد."
            )

        work_dir = xray_path.parent
        crt_path = work_dir / "mycert.crt"
        key_path = work_dir / "mycert.key"

        log_cb("[MITM] در حال تولید گواهی ریشه اختصاصی (mycert.crt / mycert.key)...")
        cmd = [str(xray_path), "tls", "cert", "--ca", "--file=mycert"]
        proc = subprocess.run(
            cmd,
            cwd=str(work_dir),
            capture_output=True,
            text=True,
            creationflags=CREATE_NO_WINDOW,
        )

        if not crt_path.exists():
            if proc.returncode != 0:
                proc = subprocess.run(
                    [str(xray_path), "tls", "cert", "--ca"],
                    cwd=str(work_dir),
                    capture_output=True,
                    text=True,
                    creationflags=CREATE_NO_WINDOW,
                )
            if proc.stdout:
                try:
                    data = json.loads(proc.stdout)
                    if "certificate" in data and "key" in data:
                        crt_path.write_text("\n".join(data["certificate"]), encoding="utf-8")
                        key_path.write_text("\n".join(data["key"]), encoding="utf-8")
                except Exception:
                    pass

        if not crt_path.exists() or not key_path.exists():
            raise RuntimeError(
                f"ساخت فایل‌های گواهی ناموفق بود.\nخروجی Xray:\n{proc.stderr or proc.stdout}"
            )

        shutil.copy2(crt_path, DATA_DIR / "mycert.crt")
        shutil.copy2(key_path, DATA_DIR / "mycert.key")
        log_cb(f"[MITM] گواهی اختصاصی ساخته شد: {crt_path}")

        if IS_WINDOWS:
            log_cb("[MITM] ارسال درخواست ادمین برای نصب در Trusted Root ویندوز...")
            params = f'-addstore -f "ROOT" "{crt_path}"'
            ret = ctypes.windll.shell32.ShellExecuteW(
                None, "runas", "certutil.exe", params, None, 1
            )
            if ret <= 32:
                raise RuntimeError("نصب گواهی توسط کاربر لغو شد یا دسترسی ادمین تایید نشد.")
            log_cb("[MITM] دستور نصب گواهی در Trusted Root اجرا شد.")
        return crt_path, key_path

    @staticmethod
    def uninstall_ca(log_cb):
        if not IS_WINDOWS:
            return
        log_cb("[MITM] ارسال درخواست ادمین برای حذف گواهی Xray از Trusted Root...")
        params = '-delstore "ROOT" "Xray Inc"'
        ret = ctypes.windll.shell32.ShellExecuteW(
            None, "runas", "certutil.exe", params, None, 1
        )
        if ret <= 32:
            raise RuntimeError("حذف گواهی توسط کاربر لغو شد.")
        log_cb("[MITM] دستور حذف گواهی اجرا شد.")


# =====================================================================
# Core Downloader & Smart Archive/Folder Importer
# =====================================================================
class CoreDownloader:
    UA = f"{APP_NAME}/{APP_VERSION} (Windows NT 10.0; Win64; x64)"

    @staticmethod
    def normalize_proxy(proxy_spec):
        if not proxy_spec:
            return None
        if isinstance(proxy_spec, int):
            return f"http://127.0.0.1:{proxy_spec}"
        s = str(proxy_spec).strip()
        if not s:
            return None
        if "://" not in s:
            s = f"http://{s}"
        return s

    @classmethod
    def _build_opener(cls, proxy_spec=None):
        handlers = []
        norm = cls.normalize_proxy(proxy_spec)
        if norm:
            handlers.append(urllib.request.ProxyHandler({"http": norm, "https": norm}))
        return urllib.request.build_opener(*handlers)

    @classmethod
    def _http_get_text(cls, url, proxy_spec=None, timeout=20):
        opener = cls._build_opener(proxy_spec)
        req = urllib.request.Request(url, headers={"User-Agent": cls.UA})
        with opener.open(req, timeout=timeout) as resp:
            return resp.read().decode("utf-8", errors="replace")

    @classmethod
    def _http_get_json(cls, url, proxy_spec=None, timeout=20):
        return json.loads(cls._http_get_text(url, proxy_spec=proxy_spec, timeout=timeout))

    @classmethod
    def _download_file(
        cls, url, dest: Path, log_cb, proxy_spec=None, progress_cb=None, cancel_event=None, timeout=60
    ):
        opener = cls._build_opener(proxy_spec)
        req = urllib.request.Request(url, headers={"User-Agent": cls.UA})
        log_cb(f"[DL] شروع دانلود از: {url}")
        with opener.open(req, timeout=timeout) as resp, open(dest, "wb") as f:
            total = int(resp.headers.get("Content-Length") or 0)
            downloaded = 0
            last_pct = -1
            while True:
                if cancel_event and cancel_event.is_set():
                    raise InterruptedError("دانلود توسط کاربر متوقف شد.")
                chunk = resp.read(65536)
                if not chunk:
                    break
                f.write(chunk)
                downloaded += len(chunk)
                if total > 0:
                    pct = int(downloaded * 100 / total)
                    if progress_cb:
                        progress_cb(pct, downloaded, total)
                    if pct >= last_pct + 20:
                        last_pct = pct
                        log_cb(f"[DL] پیشرفت {dest.name}: {pct}%")
                elif progress_cb:
                    progress_cb(-1, downloaded, 0)
        log_cb(f"[DL] دانلود کامل شد: {dest.name} ({downloaded // 1024} KB)")

    @staticmethod
    def _parse_tor_bundle_url(html: str, base_url: str = "https://www.torproject.org"):
        m = re.search(
            r'href=["\']([^"\']*tor-expert-bundle-windows-x86_64-[^"\']+\.tar\.gz)["\']',
            html,
            re.IGNORECASE,
        )
        if m:
            link = m.group(1)
            if link.startswith("http"):
                return link
            if link.startswith("//"):
                return "https:" + link
            return base_url.rstrip("/") + "/" + link.lstrip("/")
        return None

    @staticmethod
    def _parse_latest_tor_version_dir(index_html: str):
        versions = re.findall(r'href=["\'](\d+\.\d+(?:\.\d+)?)/["\']', index_html)
        if not versions:
            return None
        versions.sort(key=lambda v: tuple(int(x) for x in v.split(".")), reverse=True)
        return versions[0]

    @classmethod
    def download_warp_plus(cls, log_cb, proxy_spec=None, progress_cb=None, cancel_event=None):
        api = "https://api.github.com/repos/bepass-org/warp-plus/releases/latest"
        rel = cls._http_get_json(api, proxy_spec=proxy_spec)
        asset_url = None
        for a in rel.get("assets", []):
            name = a.get("name", "").lower()
            if "windows" in name and ("amd64" in name or "64" in name) and name.endswith(".zip"):
                asset_url = a.get("browser_download_url")
                break
        if not asset_url:
            raise RuntimeError("فایل ویندوز ۶۴ بیتی warp-plus در گیت‌هاب یافت نشد.")

        tmp_zip = DATA_DIR / "warp-plus.zip"
        try:
            cls._download_file(asset_url, tmp_zip, log_cb, proxy_spec, progress_cb, cancel_event)
            cls.import_archive(tmp_zip, log_cb)
        finally:
            tmp_zip.unlink(missing_ok=True)

    @classmethod
    def download_xray(cls, log_cb, proxy_spec=None, progress_cb=None, cancel_event=None):
        api = "https://api.github.com/repos/XTLS/Xray-core/releases/latest"
        rel = cls._http_get_json(api, proxy_spec=proxy_spec)
        asset_url = None
        for a in rel.get("assets", []):
            name = a.get("name", "").lower()
            if name == "xray-windows-64.zip" or (
                "windows-64" in name and name.endswith(".zip") and "dgst" not in name
            ):
                asset_url = a.get("browser_download_url")
                break
        if not asset_url:
            raise RuntimeError("فایل Xray-windows-64.zip در گیت‌هاب یافت نشد.")

        tmp_zip = DATA_DIR / "xray.zip"
        try:
            cls._download_file(asset_url, tmp_zip, log_cb, proxy_spec, progress_cb, cancel_event)
            cls.import_archive(tmp_zip, log_cb)
        finally:
            tmp_zip.unlink(missing_ok=True)

    @classmethod
    def download_mitm_config(cls, log_cb, proxy_spec=None, progress_cb=None, cancel_event=None):
        """Supports both .jsonc (v29+ MITM-DomainFronting-fragA.jsonc) and .json."""
        dest = DATA_DIR / "MITM_Config_Ready.json"
        candidate_urls = [
            "https://raw.githubusercontent.com/patterniha/MITM-DomainFronting/main/MITM-DomainFronting-fragA.jsonc",
            "https://raw.githubusercontent.com/patterniha/MITM-DomainFronting/main/MITM-DomainFronting-fragB.jsonc",
        ]
        try:
            items = cls._http_get_json(
                "https://api.github.com/repos/patterniha/MITM-DomainFronting/contents",
                proxy_spec=proxy_spec,
                timeout=15,
            )
            if isinstance(items, list):
                for item in items:
                    nm = str(item.get("name", "")).lower()
                    dl = item.get("download_url")
                    if nm.endswith((".jsonc", ".json")) and dl and dl not in candidate_urls:
                        candidate_urls.append(dl)
        except Exception:
            pass

        last_err = None
        for u in candidate_urls:
            try:
                cls._download_file(u, dest, log_cb, proxy_spec, progress_cb, cancel_event)
                raw = dest.read_text(encoding="utf-8")
                cleaned = strip_jsonc_comments(raw).replace("11777", "11667")
                # Validate JSON before accepting
                json.loads(cleaned)
                dest.write_text(cleaned, encoding="utf-8")
                log_cb(f"[MITM] کانفیگ معتبر با پورت امن 11667 ذخیره شد: {dest}")
                return dest
            except InterruptedError:
                raise
            except Exception as e:
                last_err = e
        raise RuntimeError(f"دانلود مستقیم کانفیگ MITM ممکن نشد: {last_err}")

    @classmethod
    def download_tor_bundle(cls, log_cb, proxy_spec=None, progress_cb=None, cancel_event=None):
        bundle_url = None
        log_cb("[DL] جستجوی آخرین نسخه Tor Expert Bundle ویندوز ۶۴ بیتی...")

        try:
            page_html = cls._http_get_text(
                "https://www.torproject.org/download/tor/", proxy_spec=proxy_spec, timeout=20
            )
            bundle_url = cls._parse_tor_bundle_url(page_html, "https://www.torproject.org")
        except Exception as e:
            log_cb(f"[WARN] صفحه اصلی Tor در دسترس نبود: {e}")

        if not bundle_url:
            for base in (
                "https://dist.torproject.org/torbrowser/",
                "https://archive.torproject.org/tor-package-archive/torbrowser/",
            ):
                try:
                    idx_html = cls._http_get_text(base, proxy_spec=proxy_spec, timeout=20)
                    ver = cls._parse_latest_tor_version_dir(idx_html)
                    if ver:
                        ver_url = f"{base}{ver}/"
                        ver_html = cls._http_get_text(ver_url, proxy_spec=proxy_spec, timeout=20)
                        bundle_url = cls._parse_tor_bundle_url(ver_html, ver_url)
                        if bundle_url:
                            break
                except Exception:
                    continue

        if not bundle_url:
            raise RuntimeError("لینک Tor Expert Bundle پیدا نشد (سایت torproject احتمالاً فیلتر است).")

        tmp_tgz = DATA_DIR / "tor-expert-bundle.tar.gz"
        try:
            cls._download_file(bundle_url, tmp_tgz, log_cb, proxy_spec, progress_cb, cancel_event, timeout=90)
            cls.import_archive(tmp_tgz, log_cb)
        finally:
            tmp_tgz.unlink(missing_ok=True)

    @staticmethod
    def _place_binary(filename: str, data_bytes: bytes, log_cb) -> bool:
        fn = Path(filename).name.lower()
        orig_name = Path(filename).name
        if fn == "warp-plus.exe":
            (CORES_DIR / "warp-plus.exe").write_bytes(data_bytes)
            log_cb("[IMPORT] warp-plus.exe نصب شد.")
            return True
        if fn in ("xray.exe", "geoip.dat", "geosite.dat"):
            (CORES_DIR / "xray" / orig_name).write_bytes(data_bytes)
            log_cb(f"[IMPORT] xray/{orig_name} نصب شد.")
            return True
        if fn in ("psiphon-tunnel-core.exe", "psiphon-tunnel-core-x86_64.exe"):
            (CORES_DIR / "psiphon" / "psiphon-tunnel-core.exe").write_bytes(data_bytes)
            log_cb("[IMPORT] psiphon/psiphon-tunnel-core.exe نصب شد.")
            return True
        if fn in ("psiphon.config", "psiphon_config.json", "psiphon-config.json"):
            (CORES_DIR / "psiphon" / "psiphon.config").write_bytes(data_bytes)
            log_cb("[IMPORT] psiphon/psiphon.config نصب شد.")
            return True
        if fn in ("tor.exe", "snowflake-client.exe", "lyrebird.exe") or fn.endswith(".dll"):
            if "tor" in filename.lower() or fn in ("tor.exe", "snowflake-client.exe") or fn.startswith("lib"):
                (CORES_DIR / "tor" / orig_name).write_bytes(data_bytes)
                if fn in ("tor.exe", "snowflake-client.exe"):
                    log_cb(f"[IMPORT] tor/{orig_name} نصب شد.")
                    return True
        return False

    @classmethod
    def import_archive(cls, file_path: Path, log_cb) -> bool:
        name_low = file_path.name.lower()
        found_any = False

        if name_low.endswith((".exe", ".config", ".json", ".jsonc", ".dat")):
            if name_low.endswith((".json", ".jsonc")) and "psiphon" not in name_low:
                raw = file_path.read_text(encoding="utf-8", errors="replace")
                cleaned = strip_jsonc_comments(raw).replace("11777", "11667")
                (DATA_DIR / "MITM_Config_Ready.json").write_text(cleaned, encoding="utf-8")
                log_cb("[IMPORT] کانفیگ MITM-DF در data/MITM_Config_Ready.json ذخیره شد.")
                return True
            found_any = cls._place_binary(file_path.name, file_path.read_bytes(), log_cb)
        elif name_low.endswith(".zip"):
            with zipfile.ZipFile(file_path, "r") as zf:
                for member in zf.namelist():
                    if not member.endswith("/"):
                        if cls._place_binary(member, zf.read(member), log_cb):
                            found_any = True
        elif name_low.endswith((".tar.gz", ".tgz")):
            with tarfile.open(file_path, "r:gz") as tf:
                for member in tf.getmembers():
                    if member.isfile():
                        f = tf.extractfile(member)
                        if f and cls._place_binary(member.name, f.read(), log_cb):
                            found_any = True
        else:
            raise ValueError("فرمت پشتیبانی نشده. فایل .zip، .tar.gz، .exe، .config یا .json انتخاب کنید.")

        if not found_any:
            log_cb("[WARN] هیچ هسته شناخته‌شده‌ای داخل این فایل پیدا نشد.")
        return found_any

    @classmethod
    def import_from_folder(cls, folder_path: Path, log_cb) -> int:
        """Scans a folder recursively and imports any valid cores & psiphon.config automatically."""
        count = 0
        for p in folder_path.rglob("*"):
            if not p.is_file():
                continue
            try:
                if cls._place_binary(str(p), p.read_bytes(), log_cb):
                    count += 1
            except Exception:
                continue
        return count


# =====================================================================
# Deep Network Scanner & ISP Diagnostic
# =====================================================================
class DeepScanner:
    @staticmethod
    def test_proxy_real_delay(
        proxy_host: str,
        proxy_port: int,
        test_urls=None,
        timeout: float = 6.0,
        allow_self_signed: bool = False,
    ):
        """
        Tests real end-to-end HTTP/HTTPS connectivity through the local proxy.
        Verifies the proxy actually reaches the open internet (not just local port open).
        """
        if not test_urls:
            test_urls = [
                "https://cp.cloudflare.com/generate_204",
                "https://www.google.com/generate_204",
                "http://cp.cloudflare.com/generate_204",
            ]

        proxy_handler = urllib.request.ProxyHandler(
            {
                "http": f"http://{proxy_host}:{proxy_port}",
                "https": f"http://{proxy_host}:{proxy_port}",
            }
        )
        ctx = ssl.create_default_context()
        if allow_self_signed:
            ctx.check_hostname = False
            ctx.verify_mode = ssl.CERT_NONE
        opener = urllib.request.build_opener(
            proxy_handler, urllib.request.HTTPSHandler(context=ctx)
        )

        last_err = "no response"
        for url in test_urls:
            req = urllib.request.Request(
                url,
                headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"},
            )
            t0 = time.perf_counter()
            try:
                with opener.open(req, timeout=timeout) as resp:
                    code = resp.getcode()
                    ms = int((time.perf_counter() - t0) * 1000)
                    if code in (200, 204, 301, 302):
                        return ms, f"HTTPS {code}" if url.startswith("https") else f"HTTP {code}"
                    last_err = f"HTTP {code}"
            except Exception as e:
                last_err = str(e)[:90]
        return None, last_err

    @staticmethod
    def probe_tls_endpoint(host_or_ip: str, port: int, sni: str, timeout: float = 2.2):
        t0 = time.perf_counter()
        try:
            raw_sock = socket.create_connection((host_or_ip, port), timeout=timeout)
            ctx = ssl.create_default_context()
            ctx.check_hostname = False
            ctx.verify_mode = ssl.CERT_NONE
            with ctx.wrap_socket(raw_sock, server_hostname=sni) as ssock:
                ssock.settimeout(timeout)
                req = (
                    f"HEAD / HTTP/1.1\r\nHost: {sni}\r\n"
                    f"User-Agent: Mozilla/5.0\r\nConnection: close\r\n\r\n"
                ).encode()
                ssock.sendall(req)
                chunk = ssock.recv(64)
                if b"HTTP/" in chunk:
                    return int((time.perf_counter() - t0) * 1000)
        except Exception:
            return None
        return None

    @staticmethod
    def probe_warp_endpoint(ip: str, port: int, timeout: float = 1.5):
        rtts = []
        try:
            for _ in range(2):
                t0 = time.perf_counter()
                with socket.create_connection((ip, 443), timeout=timeout):
                    rtts.append(int((time.perf_counter() - t0) * 1000))
            udp_sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            udp_sock.settimeout(0.3)
            try:
                udp_sock.sendto(os.urandom(148), (ip, port))
            finally:
                udp_sock.close()
            avg_ms = sum(rtts) // len(rtts)
            jitter = abs(rtts[1] - rtts[0])
            return avg_ms, jitter
        except Exception:
            return None

    @staticmethod
    def run_isp_diagnostic():
        targets = [
            ("Cloudflare (WARP)", "162.159.192.1", 443, "cloudflare.com"),
            ("Fastly (MITM-DF)", "151.101.1.69", 443, "www.fastly.com"),
            ("CDN77 (Snowflake)", "www.cdn77.com", 443, "www.cdn77.com"),
            ("GitHub API", "api.github.com", 443, "api.github.com"),
        ]
        results = []
        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
            futs = {
                pool.submit(DeepScanner.probe_tls_endpoint, host, port, sni, 2.5): label
                for label, host, port, sni in targets
            }
            for fut in concurrent.futures.as_completed(futs):
                results.append((futs[fut], fut.result()))
        return results

    @staticmethod
    def generate_candidates(mode: str, custom_cidr: str, sample_size: int):
        if custom_cidr.strip():
            cidrs = [c.strip() for c in custom_cidr.split(",") if c.strip()]
        elif mode == "WARP":
            cidrs = WARP_CIDRS
        else:
            cidrs = CDN_FRONTING_CIDRS

        all_ips = []
        for c in cidrs:
            try:
                net = ipaddress.ip_network(c, strict=False)
                if net.num_addresses > 4096:
                    base_int = int(net.network_address)
                    sampled = random.sample(
                        range(1, net.num_addresses - 1), min(sample_size * 2, 1024)
                    )
                    all_ips.extend(
                        str(ipaddress.IPv4Address(base_int + offset)) for offset in sampled
                    )
                else:
                    all_ips.extend(str(ip) for ip in net.hosts())
            except ValueError:
                continue

        if not all_ips:
            return []

        random.shuffle(all_ips)
        picked = all_ips[:sample_size]
        return [(ip, random.choice(WARP_PORTS) if mode == "WARP" else 443) for ip in picked]


# =====================================================================
# Engine Handle & Multi-Process Racing Core Manager
# =====================================================================
class EngineProcess:
    def __init__(self, engine: str, proc: subprocess.Popen, http_port: int, socks_port: int = 0):
        self.engine = engine
        self.proc = proc
        self.http_port = http_port
        self.socks_port = socks_port
        self.last_lines = []
        self._stop_read = threading.Event()

    def is_alive(self) -> bool:
        return self.proc is not None and self.proc.poll() is None

    def kill(self):
        self._stop_read.set()
        if self.proc:
            try:
                self.proc.terminate()
                try:
                    self.proc.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    self.proc.kill()
            except Exception:
                pass


class CoreManager:
    def __init__(self, log_cb):
        self.log = log_cb
        self.active_handle: EngineProcess | None = None
        self._race_handles: list[EngineProcess] = []
        self._lock = threading.Lock()

    @staticmethod
    def get_core_paths():
        return {
            "psiphon": CORES_DIR / "psiphon" / "psiphon-tunnel-core.exe",
            "psiphon_cfg": CORES_DIR / "psiphon" / "psiphon.config",
            "warp-plus": CORES_DIR / "warp-plus.exe",
            "xray": CORES_DIR / "xray" / "xray.exe",
            "tor": CORES_DIR / "tor" / "tor.exe",
            "snowflake": CORES_DIR / "tor" / "snowflake-client.exe",
        }

    @property
    def current_engine(self):
        return self.active_handle.engine if self.active_handle else None

    @property
    def current_proxy_port(self):
        return self.active_handle.http_port if self.active_handle else None

    def is_running(self) -> bool:
        return self.active_handle is not None and self.active_handle.is_alive()

    def stop_all(self, except_handle: EngineProcess | None = None):
        with self._lock:
            to_kill = list(self._race_handles)
            if self.active_handle and self.active_handle is not except_handle:
                to_kill.append(self.active_handle)
            self._race_handles = [except_handle] if except_handle else []
            if except_handle:
                self.active_handle = except_handle
            else:
                self.active_handle = None

        for h in to_kill:
            if h and h is not except_handle:
                h.kill()

    def _spawn_handle(self, cmd, cwd, engine_name, http_port, socks_port=0) -> EngineProcess:
        self.log(f"[{engine_name}] اجرا روی پورت {http_port}: {' '.join(cmd)}")
        proc = subprocess.Popen(
            cmd,
            cwd=str(cwd),
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            creationflags=CREATE_NO_WINDOW,
        )
        handle = EngineProcess(engine_name, proc, http_port, socks_port)
        with self._lock:
            self._race_handles.append(handle)

        def _reader():
            try:
                for line in proc.stdout:
                    if handle._stop_read.is_set():
                        break
                    clean = line.strip()
                    if clean:
                        handle.last_lines.append(clean)
                        if len(handle.last_lines) > 12:
                            handle.last_lines.pop(0)
                        self.log(f"  [{engine_name}] {clean}")
            except Exception:
                pass

        threading.Thread(target=_reader, daemon=True).start()
        return handle

    @staticmethod
    def build_psiphon_config(cfg_path: Path, http_port: int, socks_port: int, data_dir: Path) -> Path:
        """
        Loads user's psiphon.config (preserving sponsor/server entries) and safely overrides
        LocalHttpProxyPort, LocalSocksProxyPort, and DataRootDirectory to free local ports.
        """
        data_dir.mkdir(parents=True, exist_ok=True)
        cfg = {}
        if cfg_path.exists():
            raw = strip_jsonc_comments(cfg_path.read_text(encoding="utf-8", errors="replace"))
            cfg = json.loads(raw)
        else:
            # Minimal fallback config (works with custom builds that embed server entries)
            cfg = {
                "ClientPlatform": "Windows",
                "ClientVersion": "1",
                "UseIndistinguishableTLS": True,
                "EstablishTunnelTimeoutSeconds": 45,
            }

        cfg["LocalHttpProxyPort"] = int(http_port)
        cfg["LocalSocksProxyPort"] = int(socks_port)
        cfg["DataRootDirectory"] = str(data_dir.resolve())
        cfg.setdefault("EstablishTunnelTimeoutSeconds", 45)

        out_cfg = DATA_DIR / "psiphon_active_config.json"
        out_cfg.write_text(json.dumps(cfg, indent=2, ensure_ascii=False), encoding="utf-8")
        return out_cfg

    @staticmethod
    def patch_mitm_json(raw_text: str, xray_dir: Path, http_port: int) -> tuple[str, int]:
        """
        1) Strips JSONC comments safely.
        2) Patches conflicting Windows Hyper-V/WSL port 11777 -> 11667 and 11666 if busy.
        3) Reassigns inbound HTTP/mixed port to a guaranteed FREE local port (zero 10808 conflict!).
        4) Normalizes mycert.crt & mycert.key to absolute paths.
        """
        cleaned = strip_jsonc_comments(raw_text).replace("11777", "11667")
        cfg = json.loads(cleaned)
        inbounds = cfg.setdefault("inbounds", [])

        replaced = False
        for inb in inbounds:
            if inb.get("protocol") in ("http", "mixed"):
                inb["listen"] = "127.0.0.1"
                inb["port"] = int(http_port)
                replaced = True
                break

        if not replaced:
            inbounds.insert(
                0,
                {
                    "tag": "omnibypass-mixed-in",
                    "listen": "127.0.0.1",
                    "port": int(http_port),
                    "protocol": "mixed",
                    "settings": {"udp": True, "ip": "127.0.0.1"},
                },
            )

        crt_abs = str((xray_dir / "mycert.crt").resolve())
        key_abs = str((xray_dir / "mycert.key").resolve())

        def _fix_paths(obj):
            if isinstance(obj, dict):
                for k, v in obj.items():
                    if isinstance(v, str):
                        if v.endswith("mycert.crt") and (xray_dir / "mycert.crt").exists():
                            obj[k] = crt_abs
                        elif v.endswith("mycert.key") and (xray_dir / "mycert.key").exists():
                            obj[k] = key_abs
                    else:
                        _fix_paths(v)
            elif isinstance(obj, list):
                for item in obj:
                    _fix_paths(item)

        _fix_paths(cfg)
        return json.dumps(cfg, indent=2, ensure_ascii=False), int(http_port)

    def spawn_psiphon_core(self) -> EngineProcess:
        paths = self.get_core_paths()
        exe = paths["psiphon"]
        if not exe.exists():
            raise FileNotFoundError("فایل cores/psiphon/psiphon-tunnel-core.exe نصب نشده است.")

        http_port = find_free_port(10819)
        socks_port = find_free_port(10818)
        ps_data = DATA_DIR / "psiphon_data"
        cfg_file = self.build_psiphon_config(paths["psiphon_cfg"], http_port, socks_port, ps_data)
        cmd = [str(exe), "-config", str(cfg_file)]
        return self._spawn_handle(cmd, exe.parent, "PSIPHON_CORE", http_port, socks_port)

    def spawn_warp(self, mode="WARP", endpoint="", country="AUTO") -> EngineProcess:
        exe = self.get_core_paths()["warp-plus"]
        if not exe.exists():
            raise FileNotFoundError("فایل cores/warp-plus.exe نصب نشده است.")

        port = find_free_port(0)
        cmd = [str(exe), "-b", f"127.0.0.1:{port}"]
        if endpoint:
            cmd += ["-e", endpoint]
        else:
            cmd += ["--scan", "--rtt", "1000ms"]

        if mode == "WARP_GOOL":
            cmd.append("--gool")
        elif mode == "WARP_PSIPHON":
            cmd.append("--cfon")
            if country and country != "AUTO":
                cmd += ["--country", country]

        return self._spawn_handle(cmd, exe.parent, mode, port, port)

    def spawn_tor_snowflake(self, bridge_line: str) -> EngineProcess:
        paths = self.get_core_paths()
        tor_exe = paths["tor"]
        snow_exe = paths["snowflake"]
        if not tor_exe.exists() or not snow_exe.exists():
            raise FileNotFoundError("فایل‌های tor.exe و snowflake-client.exe در cores/tor نصب نیستند.")

        http_port = find_free_port(8118)
        socks_port = find_free_port(9050)
        tor_data = DATA_DIR / "tor_data"
        tor_data.mkdir(exist_ok=True)
        torrc_path = DATA_DIR / "torrc_snowflake"

        torrc_content = "\n".join(
            [
                f"DataDirectory {tor_data}",
                f"SocksPort 127.0.0.1:{socks_port}",
                f"HTTPTunnelPort 127.0.0.1:{http_port}",
                "UseBridges 1",
                f'ClientTransportPlugin snowflake exec "{snow_exe}"',
                bridge_line.strip(),
            ]
        )
        torrc_path.write_text(torrc_content, encoding="utf-8")
        cmd = [str(tor_exe), "-f", str(torrc_path)]
        return self._spawn_handle(cmd, tor_exe.parent, "TOR_SNOWFLAKE", http_port, socks_port)

    def spawn_mitm_df(self, config_path: Path) -> EngineProcess:
        xray_exe = self.get_core_paths()["xray"]
        if not xray_exe.exists():
            raise FileNotFoundError("فایل cores/xray/xray.exe نصب نشده است.")
        if not config_path.exists():
            raise FileNotFoundError("فایل کانفیگ MITM انتخاب نشده یا وجود ندارد.")

        for fname in ("mycert.crt", "mycert.key"):
            dst = xray_exe.parent / fname
            src = DATA_DIR / fname
            if not dst.exists() and src.exists():
                shutil.copy2(src, dst)

        if not (xray_exe.parent / "mycert.crt").exists():
            raise FileNotFoundError("گواهی mycert.crt ساخته نشده است (ابتدا از تب MITM بسازید).")

        http_port = find_free_port(10839)
        raw_text = config_path.read_text(encoding="utf-8")
        patched_text, final_port = self.patch_mitm_json(raw_text, xray_exe.parent, http_port)
        safe_config = DATA_DIR / "mitm_active_config.json"
        safe_config.write_text(patched_text, encoding="utf-8")

        cmd = [str(xray_exe), "run", "-c", str(safe_config)]
        return self._spawn_handle(cmd, xray_exe.parent, "MITM_DF", final_port, final_port)


# =====================================================================
# Pre-Launch Core Downloader Wizard
# =====================================================================
class PreLaunchDownloader:
    def __init__(self, parent=None, force_show: bool = False):
        self.parent = parent
        self.force_show = force_show
        self.settings = SettingsManager.load()
        self.cancel_event = threading.Event()
        self.downloading = False

        if parent is None:
            self.win = tk.Tk()
            apply_cyber_styles()
        else:
            self.win = tk.Toplevel(parent)
            self.win.transient(parent)
            self.win.grab_set()

        self.win.title(f"{APP_NAME} v{APP_VERSION} — دانلودر پیش‌نیازها (@natlui)")
        self.win.geometry("780x580")
        self.win.minsize(720, 530)
        self.win.configure(bg=THEME["BG"])
        self.win.protocol("WM_DELETE_WINDOW", self._enter_main_app)

        self.items_meta = [
            ("warp", "هسته WARP / Gool / Psiphon-on-WARP (warp-plus.exe)", CORES_DIR / "warp-plus.exe"),
            ("xray", "هسته Xray برای MITM + Domain Fronting (xray.exe)", CORES_DIR / "xray" / "xray.exe"),
            ("mitm_cfg", "کانفیگ آماده MITM-DF نسخه v29+ (پورت امن 11667)", DATA_DIR / "MITM_Config_Ready.json"),
            ("tor", "هسته Tor + Snowflake (tor.exe و snowflake-client.exe)", CORES_DIR / "tor" / "tor.exe"),
        ]
        self.check_vars = {}
        self.status_labels = {}
        self._build_ui()
        self._refresh_statuses()

    @staticmethod
    def has_missing_cores() -> bool:
        # Show wizard only if user has NO working core at all
        paths = CoreManager.get_core_paths()
        any_ready = (
            paths["psiphon"].exists()
            or paths["warp-plus"].exists()
            or paths["xray"].exists()
            or (paths["tor"].exists() and paths["snowflake"].exists())
        )
        return not any_ready

    def _is_item_installed(self, key: str) -> bool:
        if key == "warp":
            return (CORES_DIR / "warp-plus.exe").exists()
        if key == "xray":
            return (CORES_DIR / "xray" / "xray.exe").exists()
        if key == "mitm_cfg":
            return (DATA_DIR / "MITM_Config_Ready.json").exists()
        if key == "tor":
            return (CORES_DIR / "tor" / "tor.exe").exists() and (CORES_DIR / "tor" / "snowflake-client.exe").exists()
        return False

    def _build_ui(self):
        hdr = tk.Frame(self.win, bg=THEME["BG"], padx=18, pady=12)
        hdr.pack(fill="x")
        tk.Label(
            hdr,
            text=f"{APP_NAME} v{APP_VERSION}  //  راه‌انداز و دانلودر خودکار هسته‌ها",
            bg=THEME["BG"],
            fg=THEME["CYAN"],
            font=("Segoe UI", 13, "bold"),
        ).pack(anchor="w")
        tk.Label(
            hdr,
            text="هسته‌های مورد نیاز را دانلود کنید یا اگر پوشه هسته‌ها (از جمله psiphon-tunnel-core.exe) را دارید، یک‌جا ایمپورت کنید.",
            bg=THEME["BG"],
            fg=THEME["MUTED"],
            font=("Segoe UI", 9),
        ).pack(anchor="w", pady=(4, 0))

        card = tk.Frame(self.win, bg=THEME["CARD"], padx=16, pady=10)
        card.pack(fill="x", padx=18, pady=(0, 8))

        for key, title, _p in self.items_meta:
            var = tk.BooleanVar(value=(not self._is_item_installed(key)))
            self.check_vars[key] = var
            row = tk.Frame(card, bg=THEME["CARD"])
            row.pack(fill="x", pady=4)
            tk.Checkbutton(
                row,
                text=title,
                variable=var,
                bg=THEME["CARD"],
                fg=THEME["FG"],
                selectcolor=THEME["BLUE_BTN"],
                activebackground=THEME["CARD"],
                activeforeground="#ffffff",
                font=("Segoe UI", 10),
            ).pack(side="left")
            st = tk.Label(
                row,
                text="",
                bg=THEME["SURFACE"],
                fg=THEME["MUTED"],
                font=("Consolas", 9, "bold"),
                padx=10,
                pady=2,
                width=20,
            )
            st.pack(side="right")
            self.status_labels[key] = st

        # Psiphon status note
        ps_row = tk.Frame(card, bg=THEME["SURFACE"], padx=10, pady=6)
        ps_row.pack(fill="x", pady=(6, 0))
        self.ps_lbl = tk.Label(
            ps_row, text="", bg=THEME["SURFACE"], fg=THEME["CYAN"], font=("Segoe UI", 9, "bold")
        )
        self.ps_lbl.pack(side="left")

        proxy_card = tk.Frame(self.win, bg=THEME["CARD"], padx=16, pady=8)
        proxy_card.pack(fill="x", padx=18, pady=(0, 8))
        tk.Label(
            proxy_card,
            text="پروکسی کمکی برای دانلود (اختیاری - مثال: 127.0.0.1:10819):",
            bg=THEME["CARD"],
            fg=THEME["MUTED"],
            font=("Segoe UI", 9),
        ).pack(side="left")
        self.proxy_entry = ttk.Entry(proxy_card, width=28)
        initial_proxy = self.settings.get("dl_proxy", "")
        if not initial_proxy:
            sys_px = WindowsProxyManager.read_current_proxy()
            if sys_px.get("enable") == 1 and sys_px.get("server"):
                initial_proxy = sys_px["server"]
        self.proxy_entry.insert(0, initial_proxy)
        self.proxy_entry.pack(side="right")

        prog_wrap = tk.Frame(self.win, bg=THEME["BG"], padx=18)
        prog_wrap.pack(fill="both", expand=True)
        self.prog_lbl = tk.Label(
            prog_wrap, text="آماده...", bg=THEME["BG"], fg=THEME["CYAN"], font=("Segoe UI", 9, "bold"), anchor="w"
        )
        self.prog_lbl.pack(fill="x", pady=(0, 4))
        self.pbar = ttk.Progressbar(
            prog_wrap, style="Cyber.Horizontal.TProgressbar", mode="determinate", maximum=100
        )
        self.pbar.pack(fill="x", pady=(0, 6))

        self.mini_log = scrolledtext.ScrolledText(
            prog_wrap, height=6, bg="#030712", fg="#7dd3fc", font=("Consolas", 9), state="disabled", relief="flat"
        )
        self.mini_log.pack(fill="both", expand=True)

        btn_row = tk.Frame(self.win, bg=THEME["BG"], padx=18, pady=10)
        btn_row.pack(fill="x")
        self.btn_start = ttk.Button(
            btn_row, text="⬇ دانلود خودکار موارد انتخاب‌شده", style="Accent.TButton", command=self.start_downloads
        )
        self.btn_start.pack(side="left", padx=(0, 6))
        ttk.Button(btn_row, text="ایمپورت فایل", style="Success.TButton", command=self._offline_import).pack(
            side="left", padx=(0, 6)
        )
        ttk.Button(btn_row, text="ایمپورت از پوشه", style="Success.TButton", command=self._folder_import).pack(
            side="left", padx=(0, 6)
        )
        ttk.Button(btn_row, text="ورود به برنامه ▶", command=self._enter_main_app).pack(side="right")

        foot = tk.Frame(self.win, bg=THEME["CARD"], padx=14, pady=5)
        foot.pack(fill="x", side="bottom")
        self.dont_show_var = tk.BooleanVar(value=bool(self.settings.get("skip_prelaunch_downloader", False)))
        tk.Checkbutton(
            foot,
            text="دفعه بعد مستقیم وارد برنامه شو",
            variable=self.dont_show_var,
            bg=THEME["CARD"],
            fg=THEME["MUTED"],
            selectcolor=THEME["BG"],
            activebackground=THEME["CARD"],
            font=("Segoe UI", 8),
        ).pack(side="left")
        tg = tk.Label(
            foot, text=f"Telegram: {AUTHOR_HANDLE}", bg=THEME["CARD"], fg=THEME["CYAN"], font=("Consolas", 9, "bold"), cursor="hand2"
        )
        tg.pack(side="right")
        tg.bind("<Button-1>", lambda _e: webbrowser.open(AUTHOR_URL))

    def _log(self, msg: str):
        ts = time.strftime("%H:%M:%S")
        line = f"[{ts}] {msg}\n"

        def _app():
            self.mini_log.configure(state="normal")
            self.mini_log.insert("end", line)
            self.mini_log.see("end")
            self.mini_log.configure(state="disabled")

        self.win.after(0, _app)

    def _refresh_statuses(self):
        for key, _t, _p in self.items_meta:
            if self._is_item_installed(key):
                self.status_labels[key].configure(text="[OK] Installed", fg=THEME["GREEN"])
                self.check_vars[key].set(False)
            else:
                self.status_labels[key].configure(text="[--] Missing", fg=THEME["YELLOW"])
        ps_ok = (CORES_DIR / "psiphon" / "psiphon-tunnel-core.exe").exists()
        self.ps_lbl.configure(
            text=(
                "Psiphon-Core (مستقل): [OK] نصب‌شده"
                if ps_ok
                else "Psiphon-Core (مستقل): نصب‌نشده — با دکمه «ایمپورت از پوشه» می‌توانید psiphon-tunnel-core.exe و psiphon.config را اضافه کنید"
            ),
            fg=THEME["GREEN"] if ps_ok else THEME["CYAN"],
        )

    def _offline_import(self):
        path = filedialog.askopenfilename(
            title="انتخاب فایل هسته یا کانفیگ",
            filetypes=[("All Supported", "*.zip *.tar.gz *.tgz *.exe *.config *.json *.jsonc"), ("All Files", "*.*")],
        )
        if not path:
            return
        try:
            CoreDownloader.import_archive(Path(path), self._log)
            self._refresh_statuses()
        except Exception as e:
            self._log(f"[ERR] {e}")

    def _folder_import(self):
        folder = filedialog.askdirectory(title="انتخاب پوشه حاوی هسته‌ها (مثل پوشه پروژه قبلی)")
        if not folder:
            return
        n = CoreDownloader.import_from_folder(Path(folder), self._log)
        self._refresh_statuses()
        messagebox.showinfo("انجام شد", f"تعداد {n} فایل هسته/کانفیگ شناسایی و ایمپورت شد.", parent=self.win)

    def start_downloads(self):
        if self.downloading:
            self.cancel_event.set()
            return
        selected = [k for k, _t, _p in self.items_meta if self.check_vars[k].get()]
        if not selected:
            self._enter_main_app()
            return

        proxy_str = self.proxy_entry.get().strip()
        self.settings["dl_proxy"] = proxy_str
        SettingsManager.save(self.settings)
        self.downloading = True
        self.cancel_event.clear()
        self.btn_start.configure(text="■ توقف دانلود")
        threading.Thread(target=self._download_worker, args=(selected, proxy_str), daemon=True).start()

    def _download_worker(self, selected, proxy_str):
        total = len(selected)
        ok_cnt = 0
        for i, key in enumerate(selected, start=1):
            if self.cancel_event.is_set():
                break
            self.win.after(0, lambda k=key: self.status_labels[k].configure(text="Connecting...", fg=THEME["CYAN"]))

            def _prog(pct, dl_b, _t, k=key, idx=i):
                if pct >= 0:
                    ov = int(((idx - 1) * 100 + pct) / total)
                    self.win.after(0, lambda v=ov: self.pbar.configure(value=v))
                    self.win.after(0, lambda p=pct: self.status_labels[k].configure(text=f"{p}%", fg=THEME["CYAN"]))

            try:
                if key == "warp":
                    CoreDownloader.download_warp_plus(self._log, proxy_str, _prog, self.cancel_event)
                elif key == "xray":
                    CoreDownloader.download_xray(self._log, proxy_str, _prog, self.cancel_event)
                elif key == "mitm_cfg":
                    dest = CoreDownloader.download_mitm_config(self._log, proxy_str, _prog, self.cancel_event)
                    self.settings["mitm_config_path"] = str(dest)
                    SettingsManager.save(self.settings)
                elif key == "tor":
                    CoreDownloader.download_tor_bundle(self._log, proxy_str, _prog, self.cancel_event)
                self.win.after(0, lambda k=key: self.status_labels[k].configure(text="[OK] Done", fg=THEME["GREEN"]))
                ok_cnt += 1
            except Exception as e:
                self._log(f"[ERR] {key}: {e}")
                self.win.after(0, lambda k=key: self.status_labels[k].configure(text="[ERR] Failed", fg="#fb7185"))

        self.downloading = False

        def _done():
            self.btn_start.configure(text="⬇ دانلود خودکار موارد انتخاب‌شده")
            self.prog_lbl.configure(text=f"اتمام دانلود ({ok_cnt} از {total} موفق).")
            if ok_cnt == total and not self.cancel_event.is_set():
                self.pbar.configure(value=100)
                self.win.after(700, self._enter_main_app)

        self.win.after(0, _done)

    def _enter_main_app(self):
        self.cancel_event.set()
        self.settings["skip_prelaunch_downloader"] = bool(self.dont_show_var.get())
        self.settings["dl_proxy"] = self.proxy_entry.get().strip()
        SettingsManager.save(self.settings)
        self.win.destroy()

    def run(self):
        if self.parent is None:
            self.win.mainloop()
        else:
            self.parent.wait_window(self.win)


# =====================================================================
# Main Application GUI (OmniBypass v1.3 - Fast Race Engine)
# =====================================================================
class OmniBypassApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title(f"{APP_NAME} v{APP_VERSION}  |  by {AUTHOR_HANDLE} (t.me/natlui)")
        self.root.geometry("1060x750")
        self.root.minsize(940, 660)
        self.root.configure(bg=THEME["BG"])

        self.settings = SettingsManager.load()
        self.proxy_mgr = WindowsProxyManager()
        self.core_mgr = CoreManager(self.log)

        self.scan_stop_event = threading.Event()
        self.connect_cancel_event = threading.Event()
        self.watchdog_stop_event = threading.Event()
        self.is_connecting = False
        self.is_connected = False
        self.scanned_best_warp = ""
        self.selected_mitm_config = Path(self.settings["mitm_config_path"])

        apply_cyber_styles()
        self._build_ui()
        self._refresh_core_status()

        if self.proxy_mgr.recover_from_crash_if_needed():
            self.log("[RECOVERY] System Proxy قبلی که باز مانده بود به‌طور خودکار پاک‌سازی شد.")

        atexit.register(self._safe_cleanup)
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

    def _build_ui(self):
        top = ttk.Frame(self.root, padding=(16, 12))
        top.pack(fill="x")

        title_wrap = ttk.Frame(top)
        title_wrap.pack(side="left")
        ttk.Label(title_wrap, text=f"{APP_NAME} v{APP_VERSION}", style="Header.TLabel").pack(side="left")
        tk.Label(
            title_wrap,
            text="  //  FAST RACE ANTI-CENSORSHIP ENGINE",
            bg=THEME["BG"],
            fg=THEME["MUTED"],
            font=("Consolas", 9, "bold"),
        ).pack(side="left", pady=(4, 0))

        self.status_badge = tk.Label(
            top,
            text="DISCONNECTED",
            bg=THEME["CARD"],
            fg="#fb7185",
            font=("Consolas", 10, "bold"),
            padx=14,
            pady=5,
        )
        self.status_badge.pack(side="right")

        self.progress = ttk.Progressbar(
            self.root, style="Cyber.Horizontal.TProgressbar", mode="indeterminate"
        )
        self.progress.pack(fill="x", padx=16, pady=(0, 8))

        self.nb = ttk.Notebook(self.root)
        self.nb.pack(fill="both", expand=True, padx=16, pady=(0, 8))

        self.tab_dash = ttk.Frame(self.nb, padding=14)
        self.tab_scan = ttk.Frame(self.nb, padding=14)
        self.tab_cores = ttk.Frame(self.nb, padding=14)
        self.tab_logs = ttk.Frame(self.nb, padding=14)

        self.nb.add(self.tab_dash, text="  اتصال سریع (Dashboard)  ")
        self.nb.add(self.tab_scan, text="  اسکنر عمیق و عیب‌یاب ISP  ")
        self.nb.add(self.tab_cores, text="  هسته‌ها، دانلودر و MITM  ")
        self.nb.add(self.tab_logs, text="  لاگ زنده (Console)  ")

        self._build_dashboard_tab()
        self._build_scanner_tab()
        self._build_cores_tab()
        self._build_logs_tab()

        footer = tk.Frame(self.root, bg=THEME["CARD"], height=30)
        footer.pack(fill="x", side="bottom")
        tk.Label(
            footer,
            text=f"  {APP_NAME} v{APP_VERSION}  |  Parallel Race Mode  |  Zero Port Conflicts",
            bg=THEME["CARD"],
            fg=THEME["MUTED"],
            font=("Consolas", 9),
        ).pack(side="left", pady=5)

        tg_link = tk.Label(
            footer,
            text=f"Telegram: {AUTHOR_HANDLE} (t.me/natlui)  ",
            bg=THEME["CARD"],
            fg=THEME["CYAN"],
            font=("Consolas", 9, "bold"),
            cursor="hand2",
        )
        tg_link.pack(side="right", pady=5)
        tg_link.bind("<Button-1>", lambda _e: webbrowser.open(AUTHOR_URL))

    # ---------------- Tab 1: Dashboard ----------------
    def _build_dashboard_tab(self):
        card = ttk.Frame(self.tab_dash, style="Card.TFrame", padding=16)
        card.pack(fill="x", pady=(0, 10))

        ttk.Label(
            card,
            text="انتخاب موتور اتصال بدون سرور:",
            style="Card.TLabel",
            font=("Segoe UI", 11, "bold"),
        ).grid(row=0, column=0, sticky="w", pady=(0, 6))

        self.engine_var = tk.StringVar(value=self.settings.get("engine", "AUTO_RACE"))
        engines = [
            ("حالت مسابقه‌ای سریع (تست هم‌زمان همه هسته‌ها — اولین اتصال سالم برنده است)", "AUTO_RACE"),
            ("موتور مستقل Psiphon-Core (بدون وابستگی به WARP — سریع‌ترین در فیلترینگ شدید)", "PSIPHON_CORE"),
            ("موتور MITM + Domain Fronting (هسته Xray با پورت آزاد خودکار)", "MITM_DF"),
            ("موتور WARP استاندارد + اسکن خودکار اندپوینت", "WARP"),
            ("موتور WARP-in-WARP (حالت Gool)", "WARP_GOOL"),
            ("موتور Psiphon روی WARP (حالت CFON)", "WARP_PSIPHON"),
            ("موتور Tor + Snowflake (عبور با Domain Fronting)", "TOR_SNOWFLAKE"),
        ]
        for idx, (label, val) in enumerate(engines, start=1):
            rb = tk.Radiobutton(
                card,
                text="\u200f" + label,
                variable=self.engine_var,
                value=val,
                bg=THEME["CARD"],
                fg=THEME["FG"],
                selectcolor=THEME["BLUE_BTN"],
                activebackground=THEME["CARD"],
                activeforeground="#ffffff",
                font=("Segoe UI", 9),
            )
            rb.grid(row=idx, column=0, sticky="w", pady=2)

        opts = ttk.Frame(card, style="Card.TFrame")
        opts.grid(row=1, column=1, rowspan=7, sticky="ne", padx=(24, 0))

        self.auto_sys_proxy = tk.BooleanVar(value=bool(self.settings.get("auto_sys_proxy", True)))
        tk.Checkbutton(
            opts,
            text="\u200fفعال‌سازی خودکار System Proxy ویندوز پس از تایید HTTPS",
            variable=self.auto_sys_proxy,
            bg=THEME["CARD"],
            fg=THEME["CYAN"],
            selectcolor=THEME["BG"],
            activebackground=THEME["CARD"],
            font=("Segoe UI", 9, "bold"),
        ).pack(anchor="w", pady=(0, 5))

        self.watchdog_var = tk.BooleanVar(value=bool(self.settings.get("watchdog_enabled", True)))
        tk.Checkbutton(
            opts,
            text="\u200fپایش زنده و اتصال مجدد خودکار در صورت قطعی (Watchdog)",
            variable=self.watchdog_var,
            bg=THEME["CARD"],
            fg="#7dd3fc",
            selectcolor=THEME["BG"],
            activebackground=THEME["CARD"],
            font=("Segoe UI", 9),
        ).pack(anchor="w", pady=(0, 8))

        ttk.Label(opts, text="اندپوینت دستی WARP (اختیاری):", style="Card.TLabel").pack(anchor="w")
        self.warp_ep_entry = ttk.Entry(opts, width=28)
        self.warp_ep_entry.insert(0, self.settings.get("warp_endpoint", ""))
        self.warp_ep_entry.pack(fill="x", pady=(2, 6))

        ttk.Label(opts, text="کشور سایفون (برای حالت CFON):", style="Card.TLabel").pack(anchor="w")
        self.psiphon_country = ttk.Combobox(
            opts,
            values=["AUTO", "AT", "DE", "NL", "US", "GB", "CA", "CH", "FR", "SE", "JP"],
            width=26,
            state="readonly",
        )
        self.psiphon_country.set(self.settings.get("psiphon_country", "AUTO"))
        self.psiphon_country.pack(fill="x", pady=2)

        # Main action buttons
        btn_bar = ttk.Frame(self.tab_dash)
        btn_bar.pack(fill="x", pady=6)

        ttk.Button(
            btn_bar, text="▶ شروع اتصال سریع (Race)", style="Accent.TButton", command=self.start_connection
        ).pack(side="left", padx=(0, 8))
        ttk.Button(
            btn_bar, text="■ قطع اتصال و پاک کردن پروکسی", style="Danger.TButton", command=self.stop_connection
        ).pack(side="left", padx=(0, 8))
        ttk.Button(btn_bar, text="تست سرعت واقعی", command=self.manual_proxy_test).pack(side="left", padx=(0, 8))
        ttk.Button(btn_bar, text="ریست اضطراری پروکسی ویندوز", command=self.force_reset_proxy).pack(side="right")

        # Live Race Status Table (Shows each engine's exact status & error in real time!)
        race_card = ttk.Frame(self.tab_dash, style="Card.TFrame", padding=10)
        race_card.pack(fill="both", expand=True, pady=(4, 0))

        self.dash_summary = tk.Label(
            race_card,
            text="آماده اتصال — در حالت مسابقه‌ای سریع، تمام هسته‌های نصب‌شده هم‌زمان تست می‌شوند تا در چند ثانیه بهترین مسیر وصل شود.",
            bg=THEME["CARD"],
            fg=THEME["CYAN"],
            anchor="w",
            font=("Segoe UI", 9, "bold"),
        )
        self.dash_summary.pack(fill="x", pady=(0, 6))

        cols = ("engine", "port", "state", "detail")
        self.race_tree = ttk.Treeview(race_card, columns=cols, show="headings", height=7)
        self.race_tree.heading("engine", text="موتور (Engine)")
        self.race_tree.heading("port", text="پورت محلی")
        self.race_tree.heading("state", text="وضعیت زنده")
        self.race_tree.heading("detail", text="جزئیات / علت خطا یا پینگ واقعی")
        self.race_tree.column("engine", width=155)
        self.race_tree.column("port", width=95, anchor="center")
        self.race_tree.column("state", width=165, anchor="center")
        self.race_tree.column("detail", width=500)
        self.race_tree.pack(fill="both", expand=True)

    # ---------------- Tab 2: Deep Scanner & ISP Diagnostic ----------------
    def _build_scanner_tab(self):
        diag_bar = ttk.Frame(self.tab_scan, style="Card.TFrame", padding=10)
        diag_bar.pack(fill="x", pady=(0, 10))
        ttk.Button(
            diag_bar, text="تست وضعیت فیلترینگ ISP من", style="Success.TButton", command=self.run_isp_diag
        ).pack(side="left", padx=(0, 12))
        self.diag_lbl = ttk.Label(
            diag_bar, text="برای بررسی سریع دسترسی به Cloudflare، Fastly، CDN77 و GitHub کلیک کنید.", style="Card.TLabel"
        )
        self.diag_lbl.pack(side="left", fill="x", expand=True)

        ctrl = ttk.Frame(self.tab_scan, style="Card.TFrame", padding=12)
        ctrl.pack(fill="x", pady=(0, 10))

        ttk.Label(ctrl, text="نوع اسکن:", style="Card.TLabel").grid(row=0, column=0, padx=5, sticky="w")
        self.scan_mode = ttk.Combobox(ctrl, values=["WARP", "CDN_FRONTING"], width=15, state="readonly")
        self.scan_mode.set("WARP")
        self.scan_mode.grid(row=0, column=1, padx=5)

        ttk.Label(ctrl, text="تعداد تست:", style="Card.TLabel").grid(row=0, column=2, padx=5)
        self.scan_count = ttk.Entry(ctrl, width=7)
        self.scan_count.insert(0, str(self.settings.get("scan_count", 120)))
        self.scan_count.grid(row=0, column=3, padx=5)

        ttk.Label(ctrl, text="تعداد Thread:", style="Card.TLabel").grid(row=0, column=4, padx=5)
        self.scan_threads = ttk.Entry(ctrl, width=6)
        self.scan_threads.insert(0, str(self.settings.get("scan_threads", 25)))
        self.scan_threads.grid(row=0, column=5, padx=5)

        ttk.Label(ctrl, text="SNI (برای CDN):", style="Card.TLabel").grid(row=0, column=6, padx=5)
        self.scan_sni = ttk.Entry(ctrl, width=18)
        self.scan_sni.insert(0, self.settings.get("scan_sni", "www.reddit.com"))
        self.scan_sni.grid(row=0, column=7, padx=5)

        ttk.Label(ctrl, text="رنج CIDR دلخواه (اختیاری):", style="Card.TLabel").grid(
            row=1, column=0, columnspan=2, padx=5, pady=(8, 0), sticky="w"
        )
        self.custom_cidr = ttk.Entry(ctrl, width=42)
        self.custom_cidr.grid(row=1, column=2, columnspan=4, padx=5, pady=(8, 0), sticky="we")

        ttk.Button(ctrl, text="شروع اسکن عمیق", style="Accent.TButton", command=self.start_deep_scan).grid(
            row=1, column=6, padx=5, pady=(8, 0)
        )
        ttk.Button(ctrl, text="توقف", command=lambda: self.scan_stop_event.set()).grid(
            row=1, column=7, padx=5, pady=(8, 0)
        )

        cols = ("ip", "port", "mode", "delay", "jitter", "status")
        self.scan_tree = ttk.Treeview(self.tab_scan, columns=cols, show="headings")
        self.scan_tree.heading("ip", text="آی‌پی (IP)")
        self.scan_tree.heading("port", text="پورت")
        self.scan_tree.heading("mode", text="نوع")
        self.scan_tree.heading("delay", text="تاخیر (ms)")
        self.scan_tree.heading("jitter", text="جیتر (ms)")
        self.scan_tree.heading("status", text="وضعیت")
        self.scan_tree.column("ip", width=160)
        self.scan_tree.column("port", width=80, anchor="center")
        self.scan_tree.column("mode", width=130, anchor="center")
        self.scan_tree.column("delay", width=100, anchor="center")
        self.scan_tree.column("jitter", width=90, anchor="center")
        self.scan_tree.column("status", width=210)
        self.scan_tree.pack(fill="both", expand=True)
        self.scan_tree.bind("<Double-1>", self._on_scan_row_double_click)

        ttk.Label(
            self.tab_scan,
            text="نکته: روی هر آی‌پی تمیز WARP دابل‌کلیک کنید تا مستقیم به‌عنوان اندپوینت فعال انتخاب شود.",
            foreground=THEME["MUTED"],
        ).pack(anchor="w", pady=(6, 0))

    # ---------------- Tab 3: Cores, Auto-Downloader & MITM ----------------
    def _build_cores_tab(self):
        core_card = ttk.Frame(self.tab_cores, style="Card.TFrame", padding=12)
        core_card.pack(fill="x", pady=(0, 10))
        ttk.Label(
            core_card, text="وضعیت هسته‌های نصب‌شده (شامل Psiphon مستقل):", style="Card.TLabel", font=("Segoe UI", 10, "bold")
        ).pack(anchor="w")

        self.core_status_lbl = tk.Label(
            core_card, text="", bg=THEME["CARD"], fg="#cbd5e1", justify="left", font=("Consolas", 9)
        )
        self.core_status_lbl.pack(anchor="w", pady=6)

        dl_row = ttk.Frame(core_card, style="Card.TFrame")
        dl_row.pack(fill="x", pady=4)
        ttk.Button(
            dl_row, text="⬇ دانلودر جامع پیش‌نیازها", style="Accent.TButton", command=self.open_downloader_wizard
        ).pack(side="left", padx=(0, 6))
        ttk.Button(
            dl_row, text="ایمپورت یک‌جا از پوشه (Psiphon/Tor/...)", style="Success.TButton", command=self.import_folder_cores
        ).pack(side="left", padx=(0, 6))
        ttk.Button(
            dl_row, text="ایمپورت فایل (.zip/.tar.gz/.exe)", style="Success.TButton", command=self.import_offline_core
        ).pack(side="left", padx=(0, 6))
        ttk.Button(dl_row, text="⬇ دانلود Tor", command=lambda: self._dl_task("tor")).pack(side="left", padx=(0, 6))
        ttk.Button(dl_row, text="⬇ دانلود کانفیگ MITM", command=lambda: self._dl_task("mitm_cfg")).pack(side="left")

        mitm_card = ttk.Frame(self.tab_cores, style="Card.TFrame", padding=12)
        mitm_card.pack(fill="x", pady=(0, 10))
        ttk.Label(
            mitm_card,
            text="تنظیمات MITM + Domain Fronting (پورت آزاد خودکار + اصلاح 11777 -> 11667):",
            style="Card.TLabel",
            font=("Segoe UI", 10, "bold"),
        ).pack(anchor="w", pady=(0, 8))

        row = ttk.Frame(mitm_card, style="Card.TFrame")
        row.pack(fill="x", pady=4)
        ttk.Button(
            row, text="۱. ساخت و نصب گواهی CA در ویندوز", style="Accent.TButton", command=self.run_ca_setup
        ).pack(side="left", padx=(0, 8))
        ttk.Button(row, text="۲. انتخاب فایل کانفیگ JSON/JSONC", command=self.pick_mitm_config).pack(
            side="left", padx=(0, 8)
        )
        ttk.Button(row, text="حذف گواهی CA از ویندوز", command=self.run_ca_uninstall).pack(side="right")

        self.mitm_cfg_lbl = ttk.Label(
            mitm_card, text=f"کانفیگ فعلی: {self.selected_mitm_config}", style="Card.TLabel"
        )
        self.mitm_cfg_lbl.pack(anchor="w", pady=(6, 0))

        snow_card = ttk.Frame(self.tab_cores, style="Card.TFrame", padding=12)
        snow_card.pack(fill="both", expand=True)
        ttk.Label(
            snow_card, text="خط پل Tor Snowflake:", style="Card.TLabel", font=("Segoe UI", 10, "bold")
        ).pack(anchor="w", pady=(0, 6))
        self.snowflake_text = scrolledtext.ScrolledText(
            snow_card, height=4, bg=THEME["BG"], fg=THEME["FG"], insertbackground=THEME["CYAN"], font=("Consolas", 9), relief="flat"
        )
        self.snowflake_text.insert("1.0", self.settings.get("snowflake_bridge", DEFAULT_SNOWFLAKE_BRIDGE))
        self.snowflake_text.pack(fill="both", expand=True)

    # ---------------- Tab 4: Live Console ----------------
    def _build_logs_tab(self):
        self.log_box = scrolledtext.ScrolledText(
            self.tab_logs, bg="#030712", fg="#7dd3fc", font=("Consolas", 9), state="disabled", relief="flat"
        )
        self.log_box.pack(fill="both", expand=True)
        bar = ttk.Frame(self.tab_logs)
        bar.pack(fill="x", pady=(6, 0))
        ttk.Button(bar, text="ذخیره لاگ در فایل", command=self._save_logs).pack(side="left")
        ttk.Button(bar, text="پاک کردن لاگ‌ها", command=self._clear_logs).pack(side="right")

    # =====================================================================
    # UI Helpers & Core Status
    # =====================================================================
    def _update_race_row(self, engine: str, port: str, state: str, detail: str):
        def _upd():
            for iid in self.race_tree.get_children():
                if self.race_tree.item(iid, "values")[0] == engine:
                    self.race_tree.item(iid, values=(engine, port, state, detail))
                    return
            self.race_tree.insert("", "end", values=(engine, port, state, detail))

        self.root.after(0, _upd)

    def _clear_race_table(self):
        def _clr():
            for iid in self.race_tree.get_children():
                self.race_tree.delete(iid)

        self.root.after(0, _clr)

    def open_downloader_wizard(self):
        wiz = PreLaunchDownloader(parent=self.root, force_show=True)
        wiz.run()
        self.settings = SettingsManager.load()
        self.selected_mitm_config = Path(self.settings["mitm_config_path"])
        self.mitm_cfg_lbl.configure(text=f"کانفیگ فعلی: {self.selected_mitm_config}")
        self._refresh_core_status()

    def _set_busy(self, busy: bool):
        self.root.after(0, lambda: self.progress.start(12) if busy else self.progress.stop())

    def _save_current_settings(self):
        self.settings.update(
            {
                "engine": self.engine_var.get(),
                "auto_sys_proxy": bool(self.auto_sys_proxy.get()),
                "watchdog_enabled": bool(self.watchdog_var.get()),
                "warp_endpoint": self.warp_ep_entry.get().strip(),
                "psiphon_country": self.psiphon_country.get(),
                "mitm_config_path": str(self.selected_mitm_config),
                "snowflake_bridge": self.snowflake_text.get("1.0", "end").strip(),
                "scan_sni": self.scan_sni.get().strip(),
            }
        )
        SettingsManager.save(self.settings)

    def log(self, msg: str):
        ts = time.strftime("%H:%M:%S")
        line = f"[{ts}] {msg}\n"

        def _append():
            self.log_box.configure(state="normal")
            self.log_box.insert("end", line)
            self.log_box.see("end")
            self.log_box.configure(state="disabled")

        self.root.after(0, _append)

    def _clear_logs(self):
        self.log_box.configure(state="normal")
        self.log_box.delete("1.0", "end")
        self.log_box.configure(state="disabled")

    def _save_logs(self):
        path = filedialog.asksaveasfilename(defaultextension=".log", initialfile="omnibypass.log")
        if path:
            Path(path).write_text(self.log_box.get("1.0", "end"), encoding="utf-8")
            messagebox.showinfo("ذخیره شد", "فایل لاگ ذخیره شد.")

    def _set_status(self, badge_text: str, color: str, summary_text: str = ""):
        def _upd():
            self.status_badge.configure(text=badge_text, fg=color)
            if summary_text:
                self.dash_summary.configure(text=summary_text, fg=color)

        self.root.after(0, _upd)

    def _refresh_core_status(self):
        paths = CoreManager.get_core_paths()
        lines = []
        for name, p in paths.items():
            mark = "[OK] نصب‌شده" if p.exists() else "[--] نصب‌نشده"
            lines.append(f"{name:13s} | {mark:14s} | {p}")
        self.core_status_lbl.configure(text="\n".join(lines))

    # =====================================================================
    # Core Import & Download Actions
    # =====================================================================
    def _dl_task(self, kind: str):
        active_proxy = (
            self.core_mgr.current_proxy_port if self.is_connected else self.settings.get("dl_proxy", "")
        )
        self._set_busy(True)

        def _worker():
            try:
                if kind == "tor":
                    CoreDownloader.download_tor_bundle(self.log, proxy_spec=active_proxy)
                elif kind == "mitm_cfg":
                    dest = CoreDownloader.download_mitm_config(self.log, proxy_spec=active_proxy)
                    self.selected_mitm_config = dest
                    self.root.after(0, lambda: self.mitm_cfg_lbl.configure(text=f"کانفیگ فعلی: {dest}"))
                    self._save_current_settings()
                self.root.after(0, self._refresh_core_status)
                self.root.after(0, lambda: messagebox.showinfo("موفق", "دانلود و نصب با موفقیت انجام شد."))
            except Exception as e:
                self.log(f"[DL ERR] {e}")
                self.root.after(0, lambda err=e: messagebox.showerror("خطا در دانلود", str(err)))
            finally:
                self._set_busy(False)

        threading.Thread(target=_worker, daemon=True).start()

    def import_offline_core(self):
        path = filedialog.askopenfilename(
            title="انتخاب فایل هسته یا کانفیگ",
            filetypes=[("Supported Files", "*.zip *.tar.gz *.tgz *.exe *.config *.json *.jsonc"), ("All Files", "*.*")],
        )
        if not path:
            return
        try:
            ok = CoreDownloader.import_archive(Path(path), self.log)
            self._refresh_core_status()
            if ok:
                messagebox.showinfo("موفق", "فایل با موفقیت در پوشه صحیح نصب شد.")
        except Exception as e:
            self.log(f"[IMPORT ERR] {e}")
            messagebox.showerror("خطا", str(e))

    def import_folder_cores(self):
        folder = filedialog.askdirectory(title="انتخاب پوشه حاوی هسته‌ها (psiphon-tunnel-core / tor / xray / warp-plus)")
        if not folder:
            return
        n = CoreDownloader.import_from_folder(Path(folder), self.log)
        self._refresh_core_status()
        messagebox.showinfo("انجام شد", f"تعداد {n} فایل هسته/کانفیگ شناسایی و ایمپورت شد.")

    # =====================================================================
    # ISP Diagnostic & Deep Scanner
    # =====================================================================
    def run_isp_diag(self):
        self.diag_lbl.configure(text="در حال تست موازی وضعیت فیلترینگ...")
        self._set_busy(True)

        def _w():
            try:
                res = DeepScanner.run_isp_diagnostic()
                summary = "  |  ".join(
                    f"{lbl}: {'OK ' + str(ms) + 'ms' if ms is not None else 'BLOCKED'}"
                    for lbl, ms in res
                )
                self.log(f"[ISP DIAG] {summary}")
                self.root.after(0, lambda: self.diag_lbl.configure(text=summary))
            finally:
                self._set_busy(False)

        threading.Thread(target=_w, daemon=True).start()

    def start_deep_scan(self):
        mode = self.scan_mode.get()
        try:
            count = max(10, int(self.scan_count.get()))
            threads = max(1, min(100, int(self.scan_threads.get())))
        except ValueError:
            messagebox.showerror("خطا", "تعداد تست و Thread باید عدد معتبر باشد.")
            return

        sni = self.scan_sni.get().strip() or "www.reddit.com"
        cidr = self.custom_cidr.get().strip()
        self.scan_stop_event.clear()
        for item in self.scan_tree.get_children():
            self.scan_tree.delete(item)

        self.log(f"[SCAN] شروع اسکن عمیق ({mode}) روی {count} هدف...")
        self._set_busy(True)
        threading.Thread(
            target=self._run_scan_worker, args=(mode, cidr, count, threads, sni), daemon=True
        ).start()

    def _run_scan_worker(self, mode, cidr, count, threads, sni):
        try:
            candidates = DeepScanner.generate_candidates(mode, cidr, count)
            results = []

            def check_one(item):
                if self.scan_stop_event.is_set():
                    return None
                ip, port = item
                if mode == "WARP":
                    res = DeepScanner.probe_warp_endpoint(ip, port)
                    if res is not None:
                        return (ip, port, "WARP", res[0], res[1], "Clean")
                else:
                    ms = DeepScanner.probe_tls_endpoint(ip, port, sni)
                    if ms is not None:
                        return (ip, port, f"TLS:{sni}", ms, 0, "TLS+HTTP OK")
                return None

            with concurrent.futures.ThreadPoolExecutor(max_workers=threads) as pool:
                futs = [pool.submit(check_one, c) for c in candidates]
                for fut in concurrent.futures.as_completed(futs):
                    if self.scan_stop_event.is_set():
                        break
                    res = fut.result()
                    if res:
                        results.append(res)
                        results.sort(key=lambda x: (x[3], x[4]))
                        self.root.after(0, self._update_scan_table, list(results))

            if results:
                (DATA_DIR / "clean_ips.json").write_text(
                    json.dumps(
                        [{"ip": r[0], "port": r[1], "mode": r[2], "delay": r[3], "jitter": r[4]} for r in results[:50]],
                        indent=2,
                    ),
                    encoding="utf-8",
                )
                if mode == "WARP":
                    best = results[0]
                    self.scanned_best_warp = f"{best[0]}:{best[1]}"
                    self.log(f"[SCAN] بهترین اندپوینت WARP: {self.scanned_best_warp} ({best[3]}ms)")
            self.log(f"[SCAN] پایان اسکن. تعداد سالم: {len(results)}")
        finally:
            self._set_busy(False)

    def _update_scan_table(self, results):
        for item in self.scan_tree.get_children():
            self.scan_tree.delete(item)
        for r in results[:60]:
            self.scan_tree.insert("", "end", values=r)

    def _on_scan_row_double_click(self, _event):
        sel = self.scan_tree.selection()
        if not sel:
            return
        vals = self.scan_tree.item(sel[0], "values")
        if vals and vals[2] == "WARP":
            ep = f"{vals[0]}:{vals[1]}"
            self.warp_ep_entry.delete(0, "end")
            self.warp_ep_entry.insert(0, ep)
            self.engine_var.set("WARP")
            self._save_current_settings()
            self.nb.select(self.tab_dash)
            self.log(f"[UI] اندپوینت {ep} برای WARP انتخاب شد.")

    # =====================================================================
    # PARALLEL RACE CONNECTION ENGINE (Connects in ~4-10 seconds!)
    # =====================================================================
    def start_connection(self):
        if self.is_connecting:
            return
        self._save_current_settings()
        self.watchdog_stop_event.set()
        self.core_mgr.stop_all()
        self.connect_cancel_event.clear()
        self._clear_race_table()

        self.is_connecting = True
        self.is_connected = False
        self._set_busy(True)
        self._set_status("CONNECTING...", THEME["YELLOW"], "در حال اجرای هم‌زمان هسته‌ها و جستجوی سریع‌ترین مسیر سالم...")
        threading.Thread(target=self._race_orchestrator, daemon=True).start()

    def _probe_single_engine(self, engine: str, winner_event: threading.Event, endpoint: str, country: str, bridge: str):
        """Spawns one engine on its own free port and races until verified HTTPS or timeout."""
        handle = None
        try:
            self._update_race_row(engine, "---", "Starting...", "در حال راه‌اندازی هسته...")
            allow_self_signed = False

            if engine == "PSIPHON_CORE":
                handle = self.core_mgr.spawn_psiphon_core()
                max_wait = 32
                test_urls = ["https://cp.cloudflare.com/generate_204", "https://www.google.com/generate_204"]
            elif engine == "MITM_DF":
                handle = self.core_mgr.spawn_mitm_df(self.selected_mitm_config)
                max_wait = 14
                test_urls = ["https://www.youtube.com/", "https://www.reddit.com/"]
                allow_self_signed = True
            elif engine in ("WARP", "WARP_GOOL", "WARP_PSIPHON"):
                handle = self.core_mgr.spawn_warp(mode=engine, endpoint=endpoint, country=country)
                max_wait = 18
                test_urls = ["https://cp.cloudflare.com/generate_204", "http://cp.cloudflare.com/generate_204"]
            elif engine == "TOR_SNOWFLAKE":
                handle = self.core_mgr.spawn_tor_snowflake(bridge_line=bridge)
                max_wait = 45
                test_urls = ["https://cp.cloudflare.com/generate_204", "http://cp.cloudflare.com/generate_204"]
            else:
                return None

            port = handle.http_port
            self._update_race_row(engine, str(port), "Waiting Port", "در انتظار باز شدن پورت محلی...")

            deadline = time.time() + max_wait
            port_opened = False
            last_err = "تایم‌اوت اتصال"

            while time.time() < deadline and not winner_event.is_set() and not self.connect_cancel_event.is_set():
                if not handle.is_alive():
                    err_tail = handle.last_lines[-1] if handle.last_lines else f"exit code {handle.proc.returncode}"
                    self._update_race_row(engine, str(port), "EXITED", err_tail[:90])
                    return None

                if not port_opened:
                    if is_local_port_open(port, timeout=0.25):
                        port_opened = True
                        self._update_race_row(engine, str(port), "Verifying HTTPS", "پورت باز شد؛ در حال تست اتصال واقعی...")
                    else:
                        time.sleep(0.4)
                        continue

                ms, info = DeepScanner.test_proxy_real_delay(
                    "127.0.0.1", port, test_urls=test_urls, timeout=4.5, allow_self_signed=allow_self_signed
                )
                if ms is not None:
                    self._update_race_row(engine, str(port), f"CONNECTED ({ms}ms)", f"تایید شد: {info}")
                    return {
                        "engine": engine,
                        "handle": handle,
                        "ms": ms,
                        "info": info,
                        "test_urls": test_urls,
                        "allow_self_signed": allow_self_signed,
                    }
                last_err = info
                time.sleep(1.5)

            if winner_event.is_set():
                self._update_race_row(engine, str(port), "Stopped", "موتور سریع‌تر متصل شد")
            elif self.connect_cancel_event.is_set():
                self._update_race_row(engine, str(port), "Cancelled", "توسط کاربر لغو شد")
            else:
                reason = "پورت باز نشد (فیلتر/بسته)" if not port_opened else f"ناموفق: {last_err}"
                self._update_race_row(engine, str(port), "TIMEOUT", reason[:90])
            return None

        except FileNotFoundError as fnf:
            self._update_race_row(engine, "---", "Not Installed", str(fnf))
            return None
        except Exception as e:
            self._update_race_row(engine, "---", "ERROR", str(e)[:90])
            return None

    def _race_orchestrator(self):
        t_start = time.perf_counter()
        try:
            selected = self.engine_var.get()
            if selected == "AUTO_RACE":
                # Wave 1 (Fastest & Highest Success Rate in parallel!)
                wave1 = ["PSIPHON_CORE", "MITM_DF", "WARP", "WARP_GOOL"]
                # Wave 2 (Heavy fallback only if Wave 1 fails)
                wave2 = ["WARP_PSIPHON", "TOR_SNOWFLAKE"]
                waves = [wave1, wave2]
            else:
                waves = [[selected]]

            endpoint = self.warp_ep_entry.get().strip() or self.scanned_best_warp
            country = self.psiphon_country.get()
            bridge = self.snowflake_text.get("1.0", "end").strip()

            winner = None
            winner_event = threading.Event()

            for w_idx, engines in enumerate(waves, start=1):
                if self.connect_cancel_event.is_set() or winner:
                    break
                if len(waves) > 1:
                    self.log(f"[RACE] شروع موج {w_idx} به‌صورت هم‌زمان: {', '.join(engines)}")

                with concurrent.futures.ThreadPoolExecutor(max_workers=len(engines)) as pool:
                    futs = [
                        pool.submit(
                            self._probe_single_engine, eng, winner_event, endpoint, country, bridge
                        )
                        for eng in engines
                    ]
                    for fut in concurrent.futures.as_completed(futs):
                        res = fut.result()
                        if res and not winner:
                            winner = res
                            winner_event.set()
                            # Immediately terminate all losing cores so only the winner stays running!
                            self.core_mgr.stop_all(except_handle=winner["handle"])
                            break

                if not winner:
                    self.core_mgr.stop_all()

            if winner and not self.connect_cancel_event.is_set():
                elapsed = round(time.perf_counter() - t_start, 1)
                eng = winner["engine"]
                port = winner["handle"].http_port
                ms = winner["ms"]

                proxy_msg = "تنظیم دستی"
                if self.auto_sys_proxy.get():
                    if self.proxy_mgr.enable_proxy("127.0.0.1", port):
                        proxy_msg = f"127.0.0.1:{port} (System Proxy Active)"
                        self.log(f"[PROXY] پروکسی سیستم ویندوز روی 127.0.0.1:{port} فعال شد.")
                    else:
                        proxy_msg = "خطا در رجیستری"

                self.is_connected = True
                self.is_connecting = False
                self._set_status(
                    f"CONNECTED | {eng} ({ms}ms)",
                    THEME["GREEN"],
                    f"متصل شد در {elapsed} ثانیه  |  موتور: {eng}  |  تاخیر واقعی: {ms}ms  |  پروکسی: {proxy_msg}",
                )
                if self.watchdog_var.get():
                    self._start_watchdog(
                        eng, port, winner["test_urls"], winner["allow_self_signed"]
                    )
            else:
                self.core_mgr.stop_all()
                self.is_connected = False
                self.is_connecting = False
                self._set_status(
                    "FAILED",
                    "#fb7185",
                    "اتصال برقرار نشد — ستون «علت خطا» در جدول زیر را ببینید (پیشنهاد: هسته Psiphon-Core را از تب هسته‌ها ایمپورت کنید).",
                )
        finally:
            self._set_busy(False)

    def _start_watchdog(self, engine, port, test_urls, allow_self_signed):
        self.watchdog_stop_event.clear()

        def _watch():
            fails = 0
            while not self.watchdog_stop_event.is_set() and self.is_connected:
                if self.watchdog_stop_event.wait(30):
                    break
                if not self.core_mgr.is_running():
                    fails = 3
                else:
                    ms, _ = DeepScanner.test_proxy_real_delay(
                        "127.0.0.1", port, test_urls=test_urls, timeout=6.0, allow_self_signed=allow_self_signed
                    )
                    if ms is not None:
                        fails = 0
                        self._set_status(f"CONNECTED | {engine} ({ms}ms)", THEME["GREEN"])
                    else:
                        fails += 1
                        self.log(f"[WATCHDOG] هشدار قطعی موقت ({fails}/3)...")

                if fails >= 3 and self.is_connected:
                    self.log("[WATCHDOG] اتصال قطع شد! تلاش خودکار برای اتصال مجدد...")
                    self.is_connected = False
                    self.root.after(0, self.start_connection)
                    break

        threading.Thread(target=_watch, daemon=True).start()

    def stop_connection(self):
        self.connect_cancel_event.set()
        self.watchdog_stop_event.set()
        self.is_connecting = False
        self.is_connected = False
        self._set_busy(False)
        self.core_mgr.stop_all()
        self.proxy_mgr.disable_proxy()
        self.log("[SYS] تمام هسته‌ها متوقف و System Proxy ویندوز پاک شد.")
        self._set_status(
            "DISCONNECTED",
            "#fb7185",
            "اتصال قطع و پروکسی سیستم ویندوز به‌طور کامل پاک‌سازی شد.",
        )

    def force_reset_proxy(self):
        self.proxy_mgr.disable_proxy(force_clear=True)
        self.log("[SYS] پروکسی سیستم ویندوز به‌صورت اجباری پاک‌سازی شد.")
        messagebox.showinfo("انجام شد", "تنظیمات System Proxy ویندوز پاک و ریست شد.")

    def manual_proxy_test(self):
        port = self.core_mgr.current_proxy_port
        if not port:
            messagebox.showinfo("اطلاع", "در حال حاضر هیچ هسته‌ای فعال نیست.")
            return

        def _t():
            is_mitm = self.core_mgr.current_engine == "MITM_DF"
            urls = ["https://www.youtube.com/"] if is_mitm else ["https://cp.cloudflare.com/generate_204"]
            ms, info = DeepScanner.test_proxy_real_delay(
                "127.0.0.1", port, test_urls=urls, timeout=7.0, allow_self_signed=is_mitm
            )
            if ms is not None:
                self.log(f"[TEST] تست دستی موفق: {ms}ms ({info})")
            else:
                self.log(f"[TEST] تست دستی ناموفق: {info}")

        threading.Thread(target=_t, daemon=True).start()

    # =====================================================================
    # MITM CA & Safe Shutdown
    # =====================================================================
    def run_ca_setup(self):
        xray_path = CoreManager.get_core_paths()["xray"]
        try:
            CertManager.generate_and_install_ca(xray_path, self.log)
            messagebox.showinfo("موفق", "گواهی اختصاصی ساخته شد و درخواست نصب در Trusted Root ویندوز ارسال شد.")
        except Exception as e:
            self.log(f"[MITM ERR] {e}")
            messagebox.showerror("خطا در نصب گواهی", str(e))

    def run_ca_uninstall(self):
        try:
            CertManager.uninstall_ca(self.log)
            messagebox.showinfo("انجام شد", "درخواست حذف گواهی CA اجرا شد.")
        except Exception as e:
            self.log(f"[MITM ERR] {e}")
            messagebox.showerror("خطا", str(e))

    def pick_mitm_config(self):
        path = filedialog.askopenfilename(
            title="انتخاب فایل کانفیگ MITM (.json / .jsonc)",
            filetypes=[("JSON / JSONC", "*.json *.jsonc"), ("All Files", "*.*")],
        )
        if path:
            self.selected_mitm_config = Path(path)
            self.mitm_cfg_lbl.configure(text=f"کانفیگ فعلی: {self.selected_mitm_config}")
            self._save_current_settings()
            self.log(f"[MITM] فایل کانفیگ انتخاب شد: {self.selected_mitm_config}")

    def _safe_cleanup(self):
        try:
            self.connect_cancel_event.set()
            self.watchdog_stop_event.set()
            self.core_mgr.stop_all()
            if self.proxy_mgr.active or PROXY_LOCK_FILE.exists():
                self.proxy_mgr.disable_proxy()
        except Exception:
            pass

    def _on_close(self):
        self._save_current_settings()
        self._safe_cleanup()
        self.root.destroy()


def main():
    mutex = acquire_single_instance()
    if not mutex:
        root = tk.Tk()
        root.withdraw()
        messagebox.showwarning(APP_NAME, "یک نسخه از OmniBypass هم‌اکنون در حال اجرا است.")
        sys.exit(0)

    settings = SettingsManager.load()
    force_dl = "--downloader" in sys.argv
    skip_dl = "--skip-setup" in sys.argv

    if force_dl or (
        not skip_dl
        and not settings.get("skip_prelaunch_downloader", False)
        and PreLaunchDownloader.has_missing_cores()
    ):
        wizard = PreLaunchDownloader(parent=None, force_show=force_dl)
        wizard.run()

    root = tk.Tk()
    app = OmniBypassApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
