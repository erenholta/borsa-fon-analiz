import json
import ssl

import pandas as pd

import tefas
import veri


def test_guvenli_url():
    assert veri.guvenli_url("https://kap.org.tr/tr/Bildirim/1") == "https://kap.org.tr/tr/Bildirim/1"
    assert veri.guvenli_url("javascript:alert(1)") == ""
    assert veri.guvenli_url("file:///C:/Windows") == ""
    assert veri.guvenli_url(None) == ""


def test_disk_onbellegi_json_yazar_ve_okur(tmp_path, monkeypatch):
    monkeypatch.setattr(veri, "Path", lambda *_: tmp_path / "x.py")
    cagri = {"n": 0}

    def liste():
        cagri["n"] += 1
        return (pd.DataFrame({"ticker": ["GARAN"], "name": ["TÜRKİYE GARANTİ"]}), "kaynak")

    sarili = veri._disk_onbellek(3600)(liste)
    ilk, ikinci = sarili(), sarili()
    assert cagri["n"] == 1
    assert ikinci[0].equals(ilk[0]) and ikinci[1] == "kaynak"
    dosyalar = list((tmp_path / "kayitlar" / "onbellek").glob("*"))
    assert dosyalar and all(d.suffix == ".json" for d in dosyalar)
    json.loads(dosyalar[0].read_text(encoding="utf-8"))  # pickle değil, düz JSON


def test_tefas_sertifikasiz_baglanti_kurmaz():
    for baglam in tefas._baglamlar():
        assert baglam.verify_mode == ssl.CERT_REQUIRED
        assert baglam.check_hostname


def test_tefas_bulunamayan_fon(monkeypatch):
    monkeypatch.setattr(tefas, "_istek", lambda *a, **k: [])
    try:
        tefas.gecmis("YOKBOYLE")
        assert False, "hata bekleniyordu"
    except tefas.FonBulunamadi:
        pass


def test_tefas_karsilastirma_eksik_kodu_ayirir(monkeypatch):
    def bilgi(kod):
        if kod == "YOK":
            raise tefas.FonBulunamadi(kod)
        return {"code": kod}

    monkeypatch.setattr(tefas, "bilgi", bilgi)
    monkeypatch.setattr(tefas.time, "sleep", lambda *_: None)
    sonuc = tefas.karsilastir(["AAA", "YOK", "BBB"])
    assert [f["code"] for f in sonuc["funds"]] == ["AAA", "BBB"]
    assert sonuc["bulunamayan"] == ["YOK"]
