import numpy as np
import pandas as pd

import analiz


def test_rsi_sinirlar_icinde(fiyatlar):
    d = analiz.gostergeler(fiyatlar)
    rsi = d["RSI"].dropna()
    assert len(rsi) > 0
    assert rsi.between(0, 100).all()


def test_hareketli_ortalama_dogru(fiyatlar):
    d = analiz.gostergeler(fiyatlar)
    beklenen = fiyatlar["Close"].rolling(50).mean()
    assert np.allclose(d["SMA50"].dropna(), beklenen.dropna())


def test_surekli_yukselen_seride_rsi_yuksek():
    gun = pd.bdate_range("2024-01-01", periods=60)
    c = pd.Series(np.linspace(100, 160, 60), index=gun)
    d = analiz.gostergeler(pd.DataFrame({"Open": c, "High": c, "Low": c, "Close": c, "Volume": 1}))
    assert d["RSI"].iloc[-1] > 90


def test_sinyal_gecerli_karar_verir(fiyatlar):
    s = analiz.sinyal(analiz.gostergeler(fiyatlar))
    assert s["karar"] in {"ALINIR", "ALINMAZ", "NÖTR"}
    assert s["nedenler"]


def test_kisa_veride_sinyal_uretmez(fiyatlar):
    s = analiz.sinyal(analiz.gostergeler(fiyatlar.head(10)))
    assert s["karar"] == "VERİ YETERSİZ"


def test_getiri_hesabi():
    seri = pd.Series([100.0, 110.0, 121.0])
    assert round(analiz.getiri(seri, 2), 6) == 21.0


def test_sinyal_karnesi_ufuklari(fiyatlar):
    karne = analiz.sinyal_karnesi(analiz.gostergeler(fiyatlar))
    assert len(karne) > 0


def test_dogruluk_etiketleri():
    assert analiz.fark_yuzde(101, 100) == 1
    assert analiz.fark_yuzde(1, 0) is None
    assert analiz.durum_etiketi(0.1, 0.5).startswith("✅")
    assert analiz.durum_etiketi(1.0, 0.5).startswith("🟡")
    assert analiz.durum_etiketi(5.0, 0.5).startswith("🔴")
    assert analiz.durum_etiketi(None, 0.5).startswith("⚪")
