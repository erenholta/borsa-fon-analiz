# Yazar: erenholta (github.com/erenholta) · 2026 · Tüm hakları saklıdır.
"""Bilgisayarda bildirim: Windows'un sağ alt köşesinde çıkan uyarı (ek program/kütüphane gerekmez).

Aynı alarm için tekrar tekrar bildirim gelmemesi için durum kayitlar/bildirim_durumu.json'da tutulur.
Hiçbir yere internet üzerinden mesaj gönderilmez.
"""
from __future__ import annotations

import json
import os
import subprocess

_POWERSHELL = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "WindowsPowerShell", "v1.0", "powershell.exe")
from pathlib import Path

DURUM = Path(__file__).parent / "kayitlar" / "bildirim_durumu.json"
_POWERSHELL_APPID = r"{1AC14E77-02E7-4E5D-B744-2EB1AE5198B7}\WindowsPowerShell\v1.0\powershell.exe"


def durum_oku() -> dict:
    try:
        return json.loads(DURUM.read_text(encoding="utf-8"))
    except Exception:
        return {"alarm": {}, "kap": {}}


def durum_yaz(d: dict) -> None:
    DURUM.parent.mkdir(exist_ok=True)
    DURUM.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")


def _xml_kacis(metin: str) -> str:
    return (metin.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            .replace('"', "&quot;").replace("'", "&apos;"))


def windows_bildirim(baslik: str, metin: str) -> bool:
    """Windows 10/11 bildirimi gösterir. Windows değilse ya da başarısızsa False döner."""
    if os.name != "nt":
        return False
    xml = (f"<toast><visual><binding template='ToastGeneric'><text>{_xml_kacis(baslik)}</text>"
           f"<text>{_xml_kacis(metin)}</text></binding></visual><audio src='ms-winsoundevent:Notification.Default'/></toast>")
    betik = (
        "[Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime] | Out-Null;"
        "[Windows.Data.Xml.Dom.XmlDocument, Windows.Data.Xml.Dom.XmlDocument, ContentType = WindowsRuntime] | Out-Null;"
        "$x = New-Object Windows.Data.Xml.Dom.XmlDocument; $x.LoadXml($env:BA_TOAST);"
        f"[Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier('{_POWERSHELL_APPID}')"
        ".Show([Windows.UI.Notifications.ToastNotification]::new($x))"
    )
    try:
        # Metin komut satırına değil ortam değişkenine konur: tırnak/karakter sorunu ve komut enjeksiyonu olmaz.
        subprocess.run([_POWERSHELL, "-NoProfile", "-NonInteractive", "-Command", betik],
                       env={**os.environ, "BA_TOAST": xml}, timeout=15, check=True,
                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        return True
    except Exception:
        return False
