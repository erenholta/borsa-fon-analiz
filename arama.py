# Yazar: erenholta (github.com/erenholta) · 2026 · Tüm hakları saklıdır.
"""Hisse arama: Türkçe harf uyumlu ad düzeltme ve eşleştirme."""
from __future__ import annotations

import pandas as pd

_TR_KUCUK = str.maketrans({"I": "ı", "İ": "i"})
_ASCII = str.maketrans("ıiİIşŞğĞüÜöÖçÇâÂîÎûÛ", "iiiissgguuooccaaiiuu")


def tr_baslik(metin: str) -> str:
    """'TÜRKİYE GARANTİ BANKASI A.Ş.' → 'Türkiye Garanti Bankası A.Ş.' (Türkçe I/İ kuralıyla)."""
    kelimeler = []
    for k in str(metin).split():
        if "." in k or (len(k) <= 2 and not k.isalpha()):  # A.Ş., A1 gibi kısaltmalar olduğu gibi
            kelimeler.append(k)
            continue
        if len(k) <= 2:  # VE, İÇ → ve, iç
            kelimeler.append(k.translate(_TR_KUCUK).lower())
            continue
        k = k.translate(_TR_KUCUK).lower()
        ilk = {"i": "İ", "ı": "I"}.get(k[0], k[0].upper())
        kelimeler.append(ilk + k[1:])
    return " ".join(kelimeler)


def sade(metin: str) -> str:
    """Aramada Türkçe harf farkını yok sayar: 'YATIRIM', 'yatırım', 'yatirim' hepsi 'yatirim'."""
    return str(metin).translate(_TR_KUCUK).lower().replace("\u0307", "").translate(_ASCII)


def hisse_bul(yazilan: str, tum: pd.DataFrame, oncelik: set = frozenset()) -> str | None:
    """Listede tam eşleşme yoksa yazılanı sunucuda Türkçe uyumlu arar; en uygun hisse kodunu döndürür.
    Birden çok eşleşmede BIST 30 hisseleri öne alınır."""
    q = sade(yazilan).strip()
    if not q:
        return None
    tum = tum.assign(_o=~tum["ticker"].isin(oncelik)).sort_values(["_o", "ticker"], kind="stable")
    kod = tum["ticker"].map(sade)
    ad = tum["name"].map(sade)
    if (kod == q).any():
        return tum.loc[kod == q, "ticker"].iloc[0]
    kelimeler = q.split()
    maskeler = (kod.str.startswith(q), ad.str.startswith(q), ad.str.contains(q, regex=False),
                ad.apply(lambda a: all(k in a for k in kelimeler)))
    for maske in maskeler:  # önce BIST 30
        if (maske & ~tum["_o"]).any():
            return tum.loc[maske & ~tum["_o"], "ticker"].iloc[0]
    for maske in maskeler:
        if maske.any():
            return tum.loc[maske, "ticker"].iloc[0]
    return None
