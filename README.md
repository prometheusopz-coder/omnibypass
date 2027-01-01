# ⚡ OmniBypass

**Serverless Anti-Censorship Suite for Windows — Fast Parallel Race Engine**

[![GitHub Release](https://img.shields.io/github/v/release/prometheusopz-coder/omnibypass?style=flat-square&color=00c8ff)](https://github.com/prometheusopz-coder/omnibypass/releases)
[![GitHub Stars](https://img.shields.io/github/stars/prometheusopz-coder/omnibypass?style=flat-square&color=0077cc)](https://github.com/prometheusopz-coder/omnibypass/stargazers)
[![Platform](https://img.shields.io/badge/Platform-Windows%2010%2F11%20(x64)-0078D6?style=flat-square)](https://github.com/prometheusopz-coder/omnibypass)
[![Python](https://img.shields.io/badge/Python-3.10%2B%20(Zero%20Deps)-3776AB?style=flat-square)](https://www.python.org/)
[![License](https://img.shields.io/github/license/prometheusopz-coder/omnibypass?style=flat-square&color=00d27a)](https://github.com/prometheusopz-coder/omnibypass/blob/main/LICENSE)
[![Telegram](https://img.shields.io/badge/Telegram-%40natlui-26A5E4?style=flat-square)](https://t.me/natlui)

> **English** | **[راهنمای فارسی ↓](#-راهنمای-فارسی-omnibypass)**

**OmniBypass** is a lightweight, open-source Windows desktop application designed to maintain free internet access under severe national censorship and CDN blocks — **without requiring a paid VPS, external server, or third-party Python packages**.

Instead of relying on a single protocol that can be throttled or blocked, OmniBypass combines multiple serverless bypass cores and races them in parallel until a real, verified HTTPS connection is established.

---

## ✨ Key Features

- **Parallel Race Connection Engine (`AUTO_RACE`):** Launches available cores simultaneously on dynamically allocated free local ports. The first engine to pass a real end-to-end HTTPS verification wins in seconds, while losing processes are immediately terminated.
- **Multi-Core Serverless Architecture:** Supports **Psiphon-Core (Standalone)**, **MITM + Domain Fronting (Xray)**, **WARP / WARP-in-WARP (Gool)**, **Psiphon-on-WARP (CFON)**, and **Tor + Snowflake**.
- **Zero Port Conflicts:** Automatically allocates free local ports on `127.0.0.1` (eliminating `10808` conflicts with v2rayN/Proxifier) and patches Windows Hyper-V/WSL reserved port `11777` to `11667` in MITM configs (`.json` and `.jsonc`).
- **Crash-Safe Windows System Proxy:** Sets and clears the Windows Registry proxy with instant `WinINet` refresh, backs up your previous proxy settings, automatically recovers if the app exits unexpectedly, and includes a one-click **Force Reset Proxy** button.
- **Live Watchdog & Auto-Failover:** Continuously monitors real tunnel health every 30 seconds and automatically reconnects if the active path drops.
- **Deep Network Scanner & ISP Diagnostic:**
  - Parallel ISP diagnostic checking Cloudflare, Fastly, CDN77, and GitHub reachability.
  - Multi-threaded WARP endpoint scanner measuring average RTT and jitter.
  - Deep TLS Handshake + SNI + HTTP scanner for Domain Fronting CDNs.
- **Built-in Pre-Launch Downloader & Smart Importer:** Automatically downloads missing cores (with optional helper proxy support) or imports `.zip`, `.tar.gz`, `.exe`, `.json`/`.jsonc`, or entire core folders in one click.
- **One-Click Local CA Management (MITM-DF):** Generates a private local CA certificate (`mycert.crt` / `mycert.key`) on your machine and installs/uninstalls it cleanly in Windows `Trusted Root`.
- **100% Standard Library:** Runs out of the box on Python 3.10+ with zero `pip` dependencies, or compiles into a standalone `OmniBypass.exe`.

---

## 🚀 Supported Engines

| Engine | Core Binary | Independent of Cloudflare? | Best Use Case |
| :--- | :--- | :---: | :--- |
| **Psiphon-Core** | `psiphon-tunnel-core.exe` | ✅ Yes | Fastest fallback under heavy WARP/UDP blocking |
| **MITM + Domain Fronting** | `xray.exe` | ✅ Yes (Fastly/Google/Meta) | Direct high-speed web access (YouTube, Instagram, Reddit) |
| **WARP / Gool** | `warp-plus.exe` | ❌ Uses Cloudflare Edge | Full-tunnel low-latency browsing when UDP/Edge is open |
| **Psiphon on WARP (CFON)** | `warp-plus.exe` | ❌ Uses WARP transport | Changing exit country over WARP |
| **Tor + Snowflake** | `tor.exe` + `snowflake-client.exe` | ✅ Yes (WebRTC / CDN77) | Extreme censorship when direct IPs are blocked |

---

## 📦 Quick Start

### Option 1: Standalone Release (Recommended for Users)
1. Download the latest archive from the **[Releases](https://github.com/prometheusopz-coder/omnibypass/releases)** page and extract it.
2. Run **`OmniBypass.exe`** (or **`Launch_OmniBypass.bat`** if running from source).
3. If no cores are installed yet, the built-in **Pre-Launch Downloader** will automatically open so you can download or offline-import them.
4. On the **Dashboard**, select **Fast Race Mode** and click **Start**.

### Option 2: Run from Source / Build Standalone `.exe`
```bash
git clone [https://github.com/prometheusopz-coder/omnibypass.git](https://github.com/prometheusopz-coder/omnibypass.git)
cd omnibypass
python OmniBypass.py
```
To compile a standalone `OmniBypass.exe` for Windows (no Python required on target PCs), simply run:
```bat
Build_EXE.bat
```

---

## 📂 Directory Structure

```text
omnibypass/
├── OmniBypass.py                # Main application source (Zero external pip deps)
├── Launch_OmniBypass.bat        # Smart Windows launcher
├── Download_Cores_Only.bat      # Direct shortcut to the Core Downloader wizard
├── Build_EXE.bat                # One-click PyInstaller standalone EXE builder
├── data/
│   └── MITM_Config_Ready.json   # MITM-DomainFronting config (.json / .jsonc)
└── cores/
    ├── warp-plus.exe            # From bepass-org/warp-plus
    ├── psiphon/
    │   ├── psiphon-tunnel-core.exe
    │   └── psiphon.config
    ├── xray/
    │   ├── xray.exe             # From XTLS/Xray-core
    │   ├── geoip.dat
    │   └── geosite.dat
    └── tor/
        ├── tor.exe              # From Tor Expert Bundle (Windows x86_64)
        ├── snowflake-client.exe
        └── (*.dll)
```

---

## 🔐 Security & Privacy Notice

- **Private MITM Certificates:** Never share or publish your `mycert.crt` or `mycert.key` files. Each user must generate their own private CA certificate locally inside the app.
- **Clean Distribution:** Before repackaging for others, clear the `data/` folder (keeping only `MITM_Config_Ready.json`) and make sure no `mycert.*` files exist inside `cores/xray/`.
- **System Proxy Safety:** Always use the **Disconnect** button or close the app cleanly so Windows System Proxy is automatically restored. If your PC shuts down unexpectedly while connected, OmniBypass automatically clears the stale proxy on the next launch.

---

## 🙏 Acknowledgments

OmniBypass orchestrates the following open-source projects and methods:
- [XTLS / Xray-core](https://github.com/XTLS/Xray-core)
- [patterniha / MITM-DomainFronting](https://github.com/patterniha/MITM-DomainFronting)
- [bepass-org / warp-plus](https://github.com/bepass-org/warp-plus)
- [The Tor Project & Snowflake](https://www.torproject.org/)
- [Psiphon Tunnel Core](https://github.com/Psiphon-Labs/psiphon-tunnel-core)

---
---

<div dir="rtl">

# ⚡ راهنمای فارسی OmniBypass

**مجموعه کامل و بدون سرور دور زدن فیلترینگ برای ویندوز (موتور مسابقه‌ای سریع)**

**OmniBypass** یک اپلیکیشن دسکتاپ متن‌باز و سبک برای ویندوز است که در شرایط فیلترینگ شدید و قطعی CDNها، **بدون نیاز به خرید سرور خارجی (VPS)** و بدون نیاز به نصب هیچ کتابخانه اضافی پایتون، مسیرهای مختلف اتصال بدون سرور را به‌صورت هم‌زمان تست کرده و سریع‌ترین مسیر سالم را متصل می‌کند.

### 🔹 امکانات کلیدی
* **موتور اتصال مسابقه‌ای هم‌زمان (Parallel Race Mode):** تمام هسته‌های نصب‌شده را هم‌زمان روی پورت‌های آزاد اجرا می‌کند؛ اولین هسته‌ای که تست واقعی HTTPS را پاس کند در چند ثانیه متصل می‌شود و بقیه متوقف می‌شوند.
* **پشتیبانی از ۵ مسیر بدون سرور:** موتور مستقل **Psiphon-Core**، متد **MITM + Domain Fronting (Xray)**، **WARP / WARP-in-WARP (Gool)**، **Psiphon روی WARP (CFON)** و **Tor + Snowflake**.
* **بدون تداخل پورت:** تخصیص خودکار پورت محلی آزاد (بدون تداخل با `10808` در v2rayN/Proxifier) و اصلاح خودکار پورت `11777` به `11667` در کانفیگ‌های MITM جهت رفع ارور Hyper-V و WSL ویندوز.
* **مدیریت ایمن System Proxy ویندوز:** فعال‌سازی و پاک‌سازی آنی پروکسی در رجیستری ویندوز، بازیابی خودکار پس از کرش (Crash Recovery)، پایش زنده (Watchdog) و دکمه **ریست اضطراری پروکسی**.
* **اسکنر عمیق شبکه و عیب‌یاب ISP:** تشخیص سریع وضعیت دسترسی به Cloudflare، Fastly، CDN77 و GitHub به همراه اسکن چندرشته‌ای آی‌پی‌های تمیز WARP (تاخیر + جیتر) و اسکن TLS/SNI.
* **دانلودر خودکار و ایمپورتر یک‌کلیکی:** دانلود خودکار هسته‌ها قبل از اجرا (با پشتیبانی از پروکسی کمکی) و قابلیت ایمپورت آفلاین فایل‌های `.zip`، `.tar.gz` یا کل یک پوشه هسته‌ها.
* **خودکارسازی کامل MITM-DF:** تولید گواهی ریشه شخصی (`mycert.crt` / `mycert.key`) روی دستگاه خود کاربر و نصب/حذف یک‌کلیکی در `Trusted Root` ویندوز.

### 📌 آموزش سریع راه‌اندازی
1. آخرین نسخه را از بخش **[Releases](https://github.com/prometheusopz-coder/omnibypass/releases)** دانلود و اکسترکت کنید.
2. فایل **`OmniBypass.exe`** (یا **`Launch_OmniBypass.bat`**) را اجرا کنید.
3. در صورت نبود هسته‌ها، پنجره **دانلودر پیش‌نیازها** باز می‌شود؛ هسته‌ها را دانلود کرده یا با دکمه **«ایمپورت یک‌جا از پوشه»** وارد کنید.
4. در تب **اتصال سریع (Dashboard)** گزینه **«حالت مسابقه‌ای سریع»** را انتخاب کرده و روی **«شروع اتصال سریع»** کلیک کنید.
5. *(فقط برای متد MITM-DF)* یک بار از تب «هسته‌ها، دانلودر و MITM» روی دکمه **«۱. ساخت و نصب گواهی CA در ویندوز»** کلیک کنید.

### ⚠️ نکات امنیتی مهم
* **هرگز فایل‌های `mycert.crt` و `mycert.key` ساخته شده روی سیستم خود را در اختیار دیگران قرار ندهید.**
* قبل از ساخت نسخه اشتراکی برای دیگران، پوشه `data/` (به‌جز فایل کانفیگ خام MITM) و فایل‌های گواهی شخصی را پاک کنید.

### 📢 ارتباط و دریافت آپدیت‌ها
* **تلگرام:** [@natlui](https://t.me/natlui)
* **گزارش خطا / پیشنهادها:** [GitHub Issues](https://github.com/prometheusopz-coder/omnibypass/issues)
* **لایسنس:** منتشر شده تحت لایسنس متن‌باز MIT

</div>
