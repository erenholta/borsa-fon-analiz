import time

import bayat


def test_sure_dolunca_eski_deger_hemen_doner_yenisi_arkada_gelir():
    sayac = {"n": 0}

    @bayat.hizli(ttl=0.2)
    def yavas_kaynak(x):
        sayac["n"] += 1
        time.sleep(0.3)
        return f"{x}-{sayac['n']}"

    assert yavas_kaynak("a") == "a-1"          # ilk çağrı bekler
    time.sleep(0.25)                           # süre doldu
    t = time.perf_counter()
    assert yavas_kaynak("a") == "a-1"          # eski değer beklemeden döner
    assert time.perf_counter() - t < 0.1
    time.sleep(0.5)                            # arka plandaki tazeleme bitti
    assert yavas_kaynak("a") == "a-2"


def test_bekletmeden_veri_yoksa_none_doner():
    @bayat.hizli(ttl=60)
    def kaynak(x):
        return x * 2

    assert kaynak.bekletmeden(21) is None
    time.sleep(0.2)
    assert kaynak.bekletmeden(21) == 42


def test_donen_deger_kopya():
    @bayat.hizli(ttl=60)
    def liste():
        return [1, 2, 3]

    liste().append(4)
    assert liste() == [1, 2, 3]
