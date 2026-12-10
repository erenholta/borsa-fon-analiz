# Yazar: erenholta (github.com/erenholta) · 2026 · Tüm hakları saklıdır.
"""TEFAS'ın 2026'daki yeni veri sistemi (tefas.gov.tr/api/funds) için kendi istemcimiz.

TEFAS eski adresleri (api/DB/...) kapattı. Bu modül yeni JSON adreslerini doğrudan kullanır;
ek kütüphane gerektirmez (sadece Python'un kendi urllib'i).
Adres ve alan adları, açık kaynak borsapy kütüphanesinin (Apache-2.0) 0.11 sürümünden öğrenildi.
"""
from __future__ import annotations

import json
import ssl
import time
import urllib.error
import urllib.request
from datetime import datetime

import pandas as pd

ADRES = "https://www.tefas.gov.tr/api/funds/"
_BASLIK = {
    "Content-Type": "application/json",
    "Accept": "application/json",
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36",
    "Accept-Language": "tr-TR,tr;q=0.9",
}
# Yeni API sadece sabit dönem kodlarını kabul ediyor.
_PERIYOD = {"1d": 13, "5d": 13, "1mo": 1, "3mo": 3, "6mo": 6, "ytd": 0, "1y": 12, "2y": 36, "3y": 36, "5y": 60}

_onbellek: dict[str, tuple[float, object]] = {}


class TefasHatasi(Exception):
    pass


class FonBulunamadi(TefasHatasi):
    """Kod TEFAS'ta yok ya da fon kapanmış: tekrar denemenin anlamı yok."""


def _baglamlar():
    yield ssl.create_default_context()
    try:
        import certifi

        yield ssl.create_default_context(cafile=certifi.where())
    except ImportError:
        pass


def _istek(uc: str, govde: dict, deneme: int = 3):
    """POST + JSON zarfını aç. 429 (çok hızlı istek) ve boş/HTML cevaplarda bekleyip tekrar dener."""
    veri = json.dumps(govde).encode("utf-8")
    son_hata: Exception | None = None
    for i in range(deneme):
        if i:
            time.sleep(1.0 * i)
        for baglam in _baglamlar():  # sertifika her zaman doğrulanır; önce Windows deposu, sonra certifi
            try:
                istek = urllib.request.Request(ADRES + uc, data=veri, headers=_BASLIK, method="POST")
                with urllib.request.urlopen(istek, timeout=20, context=baglam) as y:
                    ham = y.read()
                break
            except ssl.SSLError as e:
                son_hata = e
                continue
            except urllib.error.HTTPError as e:
                if e.code == 429:
                    son_hata = TefasHatasi("TEFAS çok sık istek nedeniyle geçici olarak durdurdu (~45 sn). "
                                           "Biraz sonra tekrar dene.")
                    ham = None
                    break
                raise TefasHatasi(f"TEFAS {uc} HTTP {e.code}") from e
        else:
            continue
        if not ham:
            continue
        try:
            cevap = json.loads(ham.decode("utf-8"))
        except ValueError:
            son_hata = TefasHatasi(f"TEFAS {uc} JSON olmayan cevap döndü (bakım/engel olabilir).")
            continue
        if isinstance(cevap, dict):
            if cevap.get("errorMessage"):
                raise TefasHatasi(f"TEFAS {uc}: {cevap['errorMessage']}")
            return cevap.get("resultList") or []
        return cevap if isinstance(cevap, list) else []
    raise son_hata or TefasHatasi(f"TEFAS {uc} cevap vermedi.")


def _sayi(x):
    if x is None or x == "":
        return None
    try:
        return float(str(x).replace(",", ".")) if isinstance(x, str) else float(x)
    except ValueError:
        return None


def gecmis(kod: str, donem: str = "1y") -> pd.DataFrame:
    kod = kod.strip().upper()
    satirlar = _istek("fonFiyatBilgiGetir", {"fonKodu": kod, "dil": "TR", "periyod": _PERIYOD.get(donem, 12)})
    kayit = []
    for r in satirlar:
        t, f = r.get("tarih"), _sayi(r.get("fiyat"))
        if t and f:
            try:
                kayit.append((datetime.fromisoformat(str(t)[:10]), f))
            except ValueError:
                pass
    if not kayit:
        raise FonBulunamadi(f"{kod} için TEFAS'ta fiyat bulunamadı. Kod yanlış ya da fon kapanmış olabilir; Fon ara kutusundan seç.")
    df = pd.DataFrame(kayit, columns=["Date", "Close"]).set_index("Date").sort_index()
    return df[~df.index.duplicated(keep="last")]


def tum_getiriler(tip: str = "YAT") -> pd.DataFrame:
    """Bütün fonların 1A/3A/6A/YB/1Y/3Y/5Y getirileri (tek istek, 1 saat önbellek)."""
    anahtar = f"getiri:{tip}"
    if anahtar in _onbellek and time.time() - _onbellek[anahtar][0] < 3600:
        return _onbellek[anahtar][1]
    liste = _istek("fonGetiriBazliBilgiGetir", {
        "fonTipi": tip, "dil": "TR", "calismaTipi": 2, "donemGetiri1a": "1", "donemGetiri3a": "1",
        "donemGetiri6a": "1", "donemGetiriyb": "1", "donemGetiri1y": "1", "donemGetiri3y": "1", "donemGetiri5y": "1"})
    df = pd.DataFrame([{
        "fund_code": r.get("fonKodu"), "name": r.get("fonUnvan"), "fund_type": r.get("fonTurAciklama"),
        "return_1m": _sayi(r.get("getiri1a")), "return_3m": _sayi(r.get("getiri3a")),
        "return_6m": _sayi(r.get("getiri6a")), "return_ytd": _sayi(r.get("getiriyb")),
        "return_1y": _sayi(r.get("getiri1y")), "return_3y": _sayi(r.get("getiri3y")),
        "return_5y": _sayi(r.get("getiri5y")),
    } for r in liste if r.get("fonKodu")])
    _onbellek[anahtar] = (time.time(), df)
    return df


def bilgi(kod: str) -> dict:
    kod = kod.strip().upper()
    liste = _istek("fonBilgiGetir", {"fonKodu": kod})
    if not liste:
        raise FonBulunamadi(f"{kod} fonu TEFAS'ta bulunamadı.")
    f = liste[0]
    sonuc = {
        "fund_code": kod, "name": f.get("fonUnvan", ""), "price": _sayi(f.get("sonFiyat")),
        "fund_size": _sayi(f.get("portBuyukluk")), "investor_count": _sayi(f.get("yatirimciSayi")),
        "category": f.get("fonKategori", ""), "daily_return": _sayi(f.get("gunlukGetiri")),
        "category_rank": f.get("kategoriDerece"), "category_fund_count": f.get("kategoriFonSay"),
    }
    try:
        g = tum_getiriler("YAT")
        satir = g[g["fund_code"] == kod]
        if satir.empty:
            g = tum_getiriler("EMK")
            satir = g[g["fund_code"] == kod]
        if not satir.empty:
            sonuc.update({k: v for k, v in satir.iloc[0].to_dict().items() if k.startswith("return_") or k == "fund_type"})
    except Exception:
        pass
    return sonuc


def ara(sorgu: str, adet: int = 30) -> list[dict]:
    sonuc = _istek("fonUnvanAra", {"aranan": sorgu})
    return [{"fund_code": r.get("fonKodu", ""), "name": r.get("fonUnvan", "")} for r in sonuc[:adet] if r.get("fonKodu")]


def karsilastir(kodlar: list[str]) -> dict:
    """Bulunamayan kodlar tüm karşılaştırmayı bozmaz; ayrıca listelenir."""
    fonlar, bulunamayan = [], []
    for k in kodlar[:10]:
        try:
            fonlar.append(bilgi(k))
        except TefasHatasi:
            bulunamayan.append(k)
        time.sleep(0.3)  # TEFAS hız sınırına takılmamak için
    return {"funds": fonlar, "bulunamayan": bulunamayan}
