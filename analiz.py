"""Teknik göstergeler ve kural tabanlı sinyal.

Bütün hesaplar burada, pandas ile yapılır; veri kaynağından bağımsızdır.
Sinyal bir yatırım tavsiyesi değildir: göstergelerin basit kurallarla
yorumlanmasıdır ve her kararın nedeni ekranda yazılır.
"""
from __future__ import annotations

import numpy as np
import pandas as pd


def gostergeler(df: pd.DataFrame) -> pd.DataFrame:
    """Close sütunu olan bir tabloya gösterge sütunlarını ekler."""
    d = df.copy()
    c = d["Close"].astype(float)

    d["SMA20"] = c.rolling(20).mean()
    d["SMA50"] = c.rolling(50).mean()
    d["SMA200"] = c.rolling(200).mean()

    # RSI (14) – Wilder yumuşatması
    delta = c.diff()
    kazanc = delta.clip(lower=0).ewm(alpha=1 / 14, adjust=False, min_periods=14).mean()
    kayip = (-delta.clip(upper=0)).ewm(alpha=1 / 14, adjust=False, min_periods=14).mean()
    rs = kazanc / kayip.replace(0, np.nan)
    d["RSI"] = 100 - 100 / (1 + rs)
    d.loc[(kayip == 0) & (kazanc > 0), "RSI"] = 100.0

    # MACD (12, 26, 9)
    ema12 = c.ewm(span=12, adjust=False).mean()
    ema26 = c.ewm(span=26, adjust=False).mean()
    d["MACD"] = ema12 - ema26
    d["MACD_Sinyal"] = d["MACD"].ewm(span=9, adjust=False).mean()
    d["MACD_Hist"] = d["MACD"] - d["MACD_Sinyal"]

    # Bollinger (20, 2)
    std20 = c.rolling(20).std()
    d["BB_Ust"] = d["SMA20"] + 2 * std20
    d["BB_Alt"] = d["SMA20"] - 2 * std20
    return d


def sinyal(d: pd.DataFrame) -> dict:
    """Son satıra bakarak ALINIR / ALINMAZ / NÖTR kararı ve nedenlerini döner."""
    if len(d) < 30 or d["Close"].dropna().empty:
        return {"karar": "VERİ YETERSİZ", "puan": 0, "nedenler": ["En az 30 günlük veri gerekir."]}

    son = d.iloc[-1]
    onceki = d.iloc[-2]
    c = float(son["Close"])
    puan = 0
    nedenler: list[tuple[int, str]] = []

    def ekle(p: int, metin: str):
        nonlocal puan
        puan += p
        nedenler.append((p, metin))

    if pd.notna(son["SMA50"]):
        if c > son["SMA50"]:
            ekle(+1, "Fiyat 50 günlük ortalamanın üstünde (kısa-orta vade trend yukarı).")
        else:
            ekle(-1, "Fiyat 50 günlük ortalamanın altında (kısa-orta vade trend aşağı).")

    if pd.notna(son["SMA200"]) and pd.notna(son["SMA50"]):
        if son["SMA50"] > son["SMA200"]:
            ekle(+1, "50 günlük ortalama 200 günlüğün üstünde (uzun vade trend yukarı).")
        else:
            ekle(-1, "50 günlük ortalama 200 günlüğün altında (uzun vade trend aşağı).")

    if pd.notna(son["RSI"]):
        r = float(son["RSI"])
        if r < 30:
            ekle(+1, f"RSI {r:.0f}: aşırı satım bölgesi, tepki yükselişi gelebilir.")
        elif r > 70:
            ekle(-1, f"RSI {r:.0f}: aşırı alım bölgesi, düzeltme gelebilir.")
        else:
            ekle(0, f"RSI {r:.0f}: nötr bölge.")

    if pd.notna(son["MACD"]) and pd.notna(son["MACD_Sinyal"]):
        yukari = son["MACD"] > son["MACD_Sinyal"]
        kesisti = (onceki["MACD"] > onceki["MACD_Sinyal"]) != yukari
        if yukari:
            ekle(+1, "MACD sinyal çizgisinin üstünde" + (" (yeni yukarı kesişim)." if kesisti else "."))
        else:
            ekle(-1, "MACD sinyal çizgisinin altında" + (" (yeni aşağı kesişim)." if kesisti else "."))

    if pd.notna(son["BB_Alt"]) and pd.notna(son["BB_Ust"]):
        if c < son["BB_Alt"]:
            ekle(+1, "Fiyat Bollinger alt bandının altında (aşırı düşüş).")
        elif c > son["BB_Ust"]:
            ekle(-1, "Fiyat Bollinger üst bandının üstünde (aşırı yükseliş).")

    if puan >= 2:
        karar = "ALINIR"
    elif puan <= -2:
        karar = "ALINMAZ"
    else:
        karar = "NÖTR"
    return {"karar": karar, "puan": puan, "nedenler": [m for _, m in nedenler], "detay": nedenler}


def getiri(seri: pd.Series, gun: int) -> float | None:
    s = seri.dropna()
    if len(s) <= gun:
        return None
    return float(s.iloc[-1] / s.iloc[-1 - gun] - 1) * 100


def risk_ozet(seri: pd.Series) -> dict:
    """Günlük kapanışlardan yıllık oynaklık ve en büyük düşüş."""
    s = seri.dropna().astype(float)
    if len(s) < 20:
        return {}
    g = s.pct_change().dropna()
    oynaklik = float(g.std() * np.sqrt(252) * 100)
    dusus = float(((s / s.cummax()) - 1).min() * 100)
    return {"Yıllık oynaklık %": round(oynaklik, 1), "En büyük düşüş %": round(dusus, 1)}


def _etiket(p: int) -> str:
    return "🟢 Olumlu" if p >= 2 else ("🔴 Olumsuz" if p <= -2 else "🟡 Nötr")


def vade_gorunumu(d: pd.DataFrame) -> dict:
    """Günlük veriden kısa vade (gün-hafta) ve uzun vade (ay-yıl) görünümü.

    Olumlu = göstergeler yükselişi destekliyor. Kâr garantisi değildir.
    """
    sonuc = {"kisa": "⚪ Veri yetersiz", "uzun": "⚪ Veri yetersiz", "kisa_neden": [], "uzun_neden": []}
    if len(d) < 30:
        return sonuc
    s = d.iloc[-1]
    c = float(s["Close"])

    kp, kn = 0, []
    if pd.notna(s["SMA20"]):
        kp += 1 if c > s["SMA20"] else -1
        kn.append("Fiyat 20 günlük ortalamanın " + ("üstünde" if c > s["SMA20"] else "altında"))
    if pd.notna(s["RSI"]):
        if s["RSI"] < 30:
            kp += 1; kn.append(f"RSI {s['RSI']:.0f} (aşırı satım, tepki gelebilir)")
        elif s["RSI"] > 70:
            kp -= 1; kn.append(f"RSI {s['RSI']:.0f} (aşırı alım, düzeltme gelebilir)")
        else:
            kn.append(f"RSI {s['RSI']:.0f} (nötr)")
    if pd.notna(s["MACD"]) and pd.notna(s["MACD_Sinyal"]):
        kp += 1 if s["MACD"] > s["MACD_Sinyal"] else -1
        kn.append("MACD sinyalin " + ("üstünde" if s["MACD"] > s["MACD_Sinyal"] else "altında"))
    hafta = getiri(d["Close"], 5)
    if hafta is not None:
        kp += 1 if hafta > 0 else -1
        kn.append(f"Son 1 hafta {hafta:+.1f}%")
    sonuc["kisa"], sonuc["kisa_neden"] = _etiket(kp), kn

    up, un = 0, []
    if pd.notna(s["SMA200"]):
        up += 1 if c > s["SMA200"] else -1
        un.append("Fiyat 200 günlük ortalamanın " + ("üstünde" if c > s["SMA200"] else "altında"))
        if pd.notna(s["SMA50"]):
            up += 1 if s["SMA50"] > s["SMA200"] else -1
            un.append("50 günlük ortalama 200 günlüğün " + ("üstünde" if s["SMA50"] > s["SMA200"] else "altında"))
    elif pd.notna(s["SMA50"]):
        up += 1 if c > s["SMA50"] else -1
        un.append("Fiyat 50 günlük ortalamanın " + ("üstünde" if c > s["SMA50"] else "altında") + " (200 gün verisi yok)")
    for ad, gun in (("6 ay", 126), ("1 yıl", 252)):
        g = getiri(d["Close"], gun)
        if g is not None:
            up += 1 if g > 0 else -1
            un.append(f"Son {ad} {g:+.1f}%")
    sonuc["uzun"], sonuc["uzun_neden"] = _etiket(up), un
    return sonuc


def fon_vade_gorunumu(r1a, r3a, r6a, r1y) -> tuple[str, str]:
    """TEFAS getiri yüzdelerinden kısa/uzun vade görünümü (fonlarda günlük fiyat olduğu için)."""
    def isaret(x):
        try:
            return 1 if float(x) > 0 else -1
        except (TypeError, ValueError):
            return 0
    kisa = isaret(r1a) + isaret(r3a)
    uzun = isaret(r6a) + isaret(r1y)
    return _etiket(kisa), _etiket(uzun)


def puan_serisi(d: pd.DataFrame) -> pd.Series:
    """sinyal() ile aynı kuralları her gün için hesaplar (geriye dönük test için)."""
    c = d["Close"]
    p = pd.Series(0, index=d.index, dtype=float)
    p += np.where(d["SMA50"].notna(), np.where(c > d["SMA50"], 1, -1), 0)
    p += np.where(d["SMA200"].notna() & d["SMA50"].notna(), np.where(d["SMA50"] > d["SMA200"], 1, -1), 0)
    p += np.where(d["RSI"] < 30, 1, 0) - np.where(d["RSI"] > 70, 1, 0)
    p += np.where(d["MACD"].notna() & d["MACD_Sinyal"].notna(), np.where(d["MACD"] > d["MACD_Sinyal"], 1, -1), 0)
    p += np.where(c < d["BB_Alt"], 1, 0) - np.where(c > d["BB_Ust"], 1, 0)
    return p


def sinyal_karnesi(d: pd.DataFrame, ufuklar=(5, 20, 60)) -> pd.DataFrame:
    """Geçmişte ALINIR / ALINMAZ denen günlerden sonra fiyat ne yaptı?

    Her ufuk (iş günü) için: sinyalin tuttuğu günlerin oranı, ortalama getiri ve
    karşılaştırma için 'rastgele bir günde alsaydın' oranı.
    """
    if len(d) < 260:
        return pd.DataFrame()
    p = puan_serisi(d).iloc[200:]  # 200 günlük ortalama oluştuktan sonrası
    c = d["Close"]
    satir = []
    for n in ufuklar:
        ileri = (c.shift(-n) / c - 1).reindex(p.index) * 100
        gecerli = ileri.notna()
        taban = float((ileri[gecerli] > 0).mean() * 100) if gecerli.any() else None
        for ad, maske, tuttu in (("ALINIR", p >= 2, lambda x: x > 0), ("ALINMAZ", p <= -2, lambda x: x < 0)):
            m = maske & gecerli
            adet = int(m.sum())
            satir.append({
                "Sinyal": ad, "Sonraki": f"{n} iş günü", "Sinyal günü": adet,
                "Tutma oranı %": round(float(tuttu(ileri[m]).mean() * 100), 1) if adet else None,
                "Ortalama getiri %": round(float(ileri[m].mean()), 2) if adet else None,
                "Rastgele günde yükselme %": round(taban, 1) if taban is not None else None,
            })
    return pd.DataFrame(satir)
