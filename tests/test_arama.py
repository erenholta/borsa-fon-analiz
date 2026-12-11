import pandas as pd
import pytest

from arama import hisse_bul, sade, tr_baslik

LISTE = pd.DataFrame({
    "ticker": ["GARAN", "GARFA", "SAHOL", "BRISA", "ISCTR", "IEYHO", "THYAO"],
    "name": ["TÜRKİYE GARANTİ BANKASI A.Ş.", "GARANTİ FAKTORİNG A.Ş.", "HACI ÖMER SABANCI HOLDİNG A.Ş.",
             "BRİSA BRIDGESTONE SABANCI LASTİK", "TÜRKİYE İŞ BANKASI A.Ş.", "IŞIKLAR ENERJİ VE YAPI HOLDİNG A.Ş.",
             "TÜRK HAVA YOLLARI A.O."],
})
BIST30 = {"GARAN", "SAHOL", "ISCTR", "THYAO"}


def test_turkce_buyuk_kucuk_harf():
    assert tr_baslik("TÜRKİYE GARANTİ BANKASI A.Ş.") == "Türkiye Garanti Bankası A.Ş."
    assert tr_baslik("IŞIKLAR ENERJİ VE YAPI") == "Işıklar Enerji ve Yapı"


@pytest.mark.parametrize("yazilan", ["YATIRIM", "yatırım", "yatirim", "Yatırım"])
def test_sade_turkce_harfleri_esitler(yazilan):
    assert sade(yazilan) == "yatirim"


@pytest.mark.parametrize("yazilan, beklenen", [
    ("GARAN", "GARAN"), ("garan", "GARAN"),
    ("garanti", "GARAN"),          # BIST 30 hissesi faktoring şirketinin önüne geçer
    ("sabancı", "SAHOL"), ("sabanci", "SAHOL"),
    ("iş bankası", "ISCTR"), ("is bankasi", "ISCTR"),
    ("ışıklar", "IEYHO"), ("isiklar", "IEYHO"),
    ("hava yolları", "THYAO"),
])
def test_hisse_bul(yazilan, beklenen):
    assert hisse_bul(yazilan, LISTE, BIST30) == beklenen


def test_bulunamayan_hisse():
    assert hisse_bul("böyle bir şirket yok", LISTE, BIST30) is None
    assert hisse_bul("   ", LISTE, BIST30) is None
