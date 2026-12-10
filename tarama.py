# Yazar: erenholta (github.com/erenholta) · 2026 · Tüm hakları saklıdır.
"""Arka plan taraması: sayfa değişse de çalışmaya devam eder.

İş parçacığı (thread) Streamlit'ten bağımsız çalışır; sonuç ve ilerleme bu süreçteki
ortak bir sözlükte tutulur. Uygulama kapanırsa tarama da durur.
"""
from __future__ import annotations

import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

import analiz
import bildirim
import veri

_KILIT = threading.Lock()
ISLER: dict[str, dict] = {}


def durum(endeks: str) -> dict | None:
    return ISLER.get(endeks)


def baslat(endeks: str) -> bool:
    """Taramayı başlatır; zaten çalışıyorsa False döner."""
    with _KILIT:
        mevcut = ISLER.get(endeks)
        if mevcut and mevcut["durum"] == "çalışıyor":
            return False
        is_ = {"durum": "çalışıyor", "asama": "Hisse listesi alınıyor", "ilerleme": 0, "toplam": 1,
               "baslangic": time.time(), "bitis": None, "sonuc": None, "hata": None}
        ISLER[endeks] = is_
    threading.Thread(target=_calis, args=(endeks, is_), daemon=True, name=f"tarama-{endeks}").start()
    return True


def _calis(endeks: str, is_: dict) -> None:
    try:
        uyeler = veri.endeks_uyeleri(endeks)
        is_.update(toplam=len(uyeler) * 2, asama="Fiyat geçmişleri çekiliyor (5 yıl)")
        veriler = veri.toplu_gecmis(uyeler, "5y")
        is_["ilerleme"] = len(uyeler)

        is_["asama"] = "Analist görüşleri çekiliyor"
        analistler = {}
        with ThreadPoolExecutor(max_workers=6) as havuz:
            gelecek = {havuz.submit(veri.bist_analist, s): s for s in uyeler}
            for g in as_completed(gelecek):
                try:
                    analistler[gelecek[g]] = g.result()
                except Exception:
                    analistler[gelecek[g]] = None
                is_["ilerleme"] += 1

        is_["asama"] = "Hesaplanıyor"
        sonuc = analiz.detayli_tarama(veriler, analistler)
        sonuc["taranan"] = len(veriler)
        is_.update(durum="bitti", sonuc=sonuc, bitis=time.time(), asama="Bitti", ilerleme=is_["toplam"])
        n = len(sonuc["kisa"]) + len(sonuc["uzun"])
        bildirim.windows_bildirim("🏆 Fırsat taraması bitti", f"{len(veriler)} hisse tarandı, {n} sonuç bulundu.")
    except Exception as e:  # noqa: BLE001
        is_.update(durum="hata", hata=str(e), bitis=time.time(), asama="Hata")
