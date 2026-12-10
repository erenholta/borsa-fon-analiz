# Yazar: erenholta (github.com/erenholta) · 2026 · Tüm hakları saklıdır.
"""Borsa & Fon Analiz – masaüstü başlatıcı.

Masaüstündeki simge bu dosyayı pythonw ile (siyah pencere olmadan) çalıştırır:
  1. Uygulama sunucusunu arka planda, sadece bu bilgisayara açık şekilde başlatır.
  2. Microsoft Edge'i "uygulama penceresi" olarak açar (adres çubuğu ve sekmeler olmadan).
  3. Pencere kapanınca sunucuyu da kapatır; arkada hiçbir şey çalışır kalmaz.
"""
from __future__ import annotations

import ctypes
import os
import socket
import subprocess

_POWERSHELL = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "WindowsPowerShell", "v1.0", "powershell.exe")
import sys
import time
import urllib.request
import webbrowser
from pathlib import Path

KLASOR = Path(__file__).resolve().parent
VERI = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "BorsaFonAnaliz"
BASLIK = "Borsa & Fon Analiz"
GIZLI = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def mesaj(metin: str) -> None:
    try:
        ctypes.windll.user32.MessageBoxW(0, metin, BASLIK, 0x40)
    except Exception:
        print(metin)


def bos_port() -> int:
    for port in range(8501, 8531):
        with socket.socket() as s:
            try:
                s.bind(("127.0.0.1", port))
                return port
            except OSError:
                continue
    raise RuntimeError("Boş port bulunamadı (8501-8530).")


def hazir_mi(port: int) -> bool:
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/_stcore/health", timeout=1) as y:
            return y.read().strip() == b"ok"
    except Exception:
        return False


def edge_bul() -> str | None:
    for kok in (os.environ.get("ProgramFiles(x86)"), os.environ.get("ProgramFiles"), os.environ.get("LOCALAPPDATA")):
        if kok:
            yol = Path(kok) / "Microsoft" / "Edge" / "Application" / "msedge.exe"
            if yol.exists():
                return str(yol)
    return None


def pencere_acik_mi() -> bool:
    """Bizim pencere profilimizle (BorsaFonAnaliz\\pencere) çalışan bir Edge işlemi var mı?
    Pencere başlığına değil işlemin kendisine bakar; böylece yanlışlıkla erken kapanmaz."""
    komut = ("(Get-CimInstance Win32_Process -Filter \"Name='msedge.exe'\" | "
             "Where-Object { $_.CommandLine -like '*BorsaFonAnaliz*pencere*' } | Measure-Object).Count")
    try:
        cikti = subprocess.run([_POWERSHELL, "-NoProfile", "-NonInteractive", "-Command", komut],
                               capture_output=True, text=True, creationflags=GIZLI, timeout=30).stdout.strip()
        return int(cikti or "0") > 0
    except Exception:
        return True  # emin değilsek kapatmayalım


def main() -> None:
    VERI.mkdir(parents=True, exist_ok=True)
    port = bos_port()
    log = open(VERI / "sunucu.log", "w", encoding="utf-8")
    sunucu = subprocess.Popen(
        [sys.executable, "-m", "streamlit", "run", str(KLASOR / "app.py"),
         "--server.port", str(port), "--server.address", "127.0.0.1", "--server.headless", "true",
         "--logger.level", "error", "--browser.gatherUsageStats", "false",
         "--server.enableXsrfProtection", "true", "--server.enableWebsocketCompression", "true",
         "--server.runOnSave", "false", "--client.toolbarMode", "minimal"],
        cwd=str(KLASOR), stdout=log, stderr=log, creationflags=GIZLI)
    try:
        for _ in range(120):  # en fazla 60 sn bekle
            if hazir_mi(port):
                break
            if sunucu.poll() is not None:
                mesaj(f"Uygulama başlatılamadı. Ayrıntı: {VERI / 'sunucu.log'}")
                return
            time.sleep(0.5)
        else:
            mesaj("Uygulama 60 saniyede açılamadı. İnternet bağlantısını kontrol edip tekrar dene.")
            return

        adres = f"http://127.0.0.1:{port}"
        edge = edge_bul()
        if not edge:
            webbrowser.open(adres)
            mesaj("Microsoft Edge bulunamadı; uygulama tarayıcıda açıldı. Kapatmak için bu pencereye Tamam de.")
            return
        subprocess.Popen([edge, f"--app={adres}", f"--user-data-dir={VERI / 'pencere'}",
                          "--window-size=1440,920", "--no-first-run", "--no-default-browser-check"])
        time.sleep(8)  # pencerenin açılması için
        while pencere_acik_mi():
            time.sleep(4)
    finally:
        sunucu.terminate()
        try:
            sunucu.wait(timeout=10)
        except Exception:
            sunucu.kill()
        log.close()


if __name__ == "__main__":
    main()
