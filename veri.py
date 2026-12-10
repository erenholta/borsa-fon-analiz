# Yazar: erenholta (github.com/erenholta) · 2026 · Tüm hakları saklıdır.
"""Veri kaynakları: BIST, TEFAS fonları, döviz/altın, kripto (BtcTurk), yurt dışı.

borsapy  -> BIST hisse, TEFAS fon, döviz/altın, kripto
yfinance -> yurt dışı hisse ve kripto (USD)
BIST verisi ücretsiz kaynaklarda yaklaşık 15 dakika gecikmelidir; fon fiyatları günlüktür.
"""
from __future__ import annotations

import pandas as pd

TURLER = ["BIST Hisse", "TEFAS Fon", "Döviz / Altın", "Kripto (TL)", "Yurt Dışı"]

ORNEK = {
    "BIST Hisse": "THYAO",
    "TEFAS Fon": "TTE",
    "Döviz / Altın": "USD",
    "Kripto (TL)": "BTCTRY",
    "Yurt Dışı": "AAPL",
}

IPUCU = {
    "BIST Hisse": "Hisse kodu: THYAO, ASELS, KCHOL…",
    "TEFAS Fon": "Fon kodu: TTE, AAK, YAF…",
    "Döviz / Altın": "USD, EUR, GBP, gram-altin, ons-altin, gumus, BRENT",
    "Kripto (TL)": "BtcTurk çifti: BTCTRY, ETHTRY, AVAXTRY…",
    "Yurt Dışı": "Yahoo kodu: AAPL, NVDA, MSFT, BTC-USD, ^GSPC…",
}


def _duzelt(df: pd.DataFrame) -> pd.DataFrame:
    if df is None or len(df) == 0:
        raise ValueError("Veri gelmedi.")
    df = df.copy()
    if "Close" not in df.columns:
        for aday in ("Price", "Fiyat", "close", "price"):
            if aday in df.columns:
                df = df.rename(columns={aday: "Close"})
                break
    if "Close" not in df.columns:
        raise ValueError(f"Fiyat sütunu bulunamadı: {list(df.columns)}")
    df.index = pd.to_datetime(df.index)
    if getattr(df.index, "tz", None) is not None:
        df.index = df.index.tz_localize(None)
    return df.sort_index()


import logging
import time
from pathlib import Path

_LOG = Path(__file__).parent / "kayitlar" / "hata.log"
_LOG.parent.mkdir(exist_ok=True)
logging.basicConfig(filename=_LOG, level=logging.WARNING, encoding="utf-8",
                    format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("borsa-analiz")

# yedek kaynak (Yahoo Finance) sembolleri
_YF_FX = {"USD": "USDTRY=X", "EUR": "EURTRY=X", "GBP": "GBPTRY=X", "CHF": "CHFTRY=X",
          "JPY": "JPYTRY=X", "ons-altin": "GC=F", "BRENT": "BZ=F", "gumus": "SI=F"}


_ZAMAN_HAVUZU = None


def _sureli(fn, sn: float):
    """fn'i en fazla `sn` saniye bekler. Kaynak takılırsa
    TimeoutError verir; program yedek kaynağa geçer, sayfa beklemez."""
    global _ZAMAN_HAVUZU
    from concurrent.futures import ThreadPoolExecutor, TimeoutError as _TE

    if _ZAMAN_HAVUZU is None:
        _ZAMAN_HAVUZU = ThreadPoolExecutor(max_workers=16, thread_name_prefix="kaynak")
    gorev = _ZAMAN_HAVUZU.submit(fn)
    try:
        return gorev.result(timeout=sn)
    except _TE:
        raise TimeoutError(f"kaynak {sn:.0f} sn içinde cevap vermedi") from None


def _dene(is_adi: str, fn, deneme: int = 2, bekle: float = 1.5, sure: float = 10):
    """Geçici ağ hatalarına karşı tekrar dener; her hatayı hata.log'a yazar. Her deneme en fazla `sure` sn."""
    son_hata = None
    for i in range(deneme):
        try:
            return _sureli(fn, sure)
        except Exception as e:
            son_hata = e
            log.warning("%s başarısız (deneme %d): %s", is_adi, i + 1, e)
            if type(e).__name__ in ("FonBulunamadi", "TickerNotFoundError", "TimeoutError"):
                break  # olmayan kod: tekrar denemek boşuna bekletir
            if i + 1 < deneme:
                time.sleep(bekle)
    raise son_hata


def _etiketle(df: pd.DataFrame, kaynak_adi: str, yedek: bool = False) -> pd.DataFrame:
    df.attrs["kaynak"] = kaynak_adi
    df.attrs["yedek"] = yedek
    return df


def _yf(sembol: str, donem: str, aralik: str = "1d") -> pd.DataFrame:
    import yfinance as yf

    return _duzelt(yf.Ticker(sembol).history(period=donem, interval=aralik))


def gecmis(tur: str, sembol: str, donem: str = "1y", aralik: str = "1d") -> pd.DataFrame:
    """Fiyat geçmişi. Ana kaynak çalışmazsa yedek kaynağa geçer; kullanılan kaynak df.attrs['kaynak']'tadır."""
    sembol = sembol.strip()
    if tur == "Yurt Dışı":
        return _etiketle(_dene(f"Yahoo {sembol}", lambda: _yf(sembol, donem, aralik)), "Yahoo Finance")

    import borsapy as bp

    s = sembol.upper()
    if tur == "BIST Hisse":
        try:
            return _etiketle(_dene(f"BIST {s}", lambda: _duzelt(bp.Ticker(s).history(period=donem, interval=aralik))),
                             "TradingView (Borsa İstanbul verisi)")
        except Exception:
            return _etiketle(_dene(f"BIST yedek {s}", lambda: _yf(s + ".IS", donem, aralik)),
                             "Yahoo Finance (YEDEK kaynak)", yedek=True)
    if tur == "TEFAS Fon":
        gun_ici = aralik != "1d"
        import tefas

        df = _etiketle(_dene(f"TEFAS {s}", lambda: _duzelt(tefas.gecmis(s, "1mo" if gun_ici else donem))), "TEFAS")
        if gun_ici:
            df.attrs["not"] = "Fonlar günde bir fiyatlandığı için saatlik/günlük görünüm yerine son 1 ay gösteriliyor."
        return df
    if tur == "Döviz / Altın":
        kod = sembol if "-" in sembol else s
        try:
            return _etiketle(_dene(f"Döviz {kod}", lambda: _duzelt(bp.FX(kod).history(period=donem, interval=aralik))),
                             "doviz.com / canlidoviz / TradingView")
        except Exception:
            if kod in _YF_FX:
                return _etiketle(_dene(f"Döviz yedek {kod}", lambda: _yf(_YF_FX[kod], donem, aralik)),
                                 "Yahoo Finance (YEDEK kaynak)", yedek=True)
            raise
    if tur == "Kripto (TL)":
        try:
            return _etiketle(_dene(f"Kripto {s}", lambda: _duzelt(bp.Crypto(s).history(period=donem, interval=aralik))), "BtcTurk")
        except Exception:
            yf_kod = s.replace("TRY", "-TRY")
            return _etiketle(_dene(f"Kripto yedek {s}", lambda: _yf(yf_kod, donem, aralik)),
                             "Yahoo Finance (YEDEK kaynak)", yedek=True)
    raise ValueError(f"Bilinmeyen tür: {tur}")


def son_fiyat(tur: str, sembol: str) -> float:
    """Güncel fiyat; olmazsa son kapanış. Mantıksız değerleri (0, negatif, boş) reddeder."""
    fiyat = None
    try:
        import borsapy as bp

        s = sembol.strip()
        if tur == "BIST Hisse":
            fiyat = float(_dene("anlık BIST", lambda: bp.Ticker(s.upper()).fast_info["last_price"], 1, sure=5))
        elif tur == "Döviz / Altın":
            fiyat = float(_dene("anlık döviz", lambda: bp.FX(s if "-" in s else s.upper()).current["last"], 1, sure=5))
        elif tur == "Kripto (TL)":
            fiyat = float(_dene("anlık kripto", lambda: bp.Crypto(s.upper()).current["last"], 1, sure=5))
        elif tur == "TEFAS Fon":
            import tefas

            fiyat = float(_dene("anlık fon", lambda: tefas.bilgi(s)["price"], 1, sure=8))
    except Exception:
        fiyat = None
    if fiyat is None or not (fiyat > 0):
        fiyat = float(gecmis(tur, sembol, "1mo")["Close"].dropna().iloc[-1])
    if not (fiyat > 0):
        raise ValueError("Kaynaktan geçersiz fiyat geldi.")
    return fiyat


def tazelik(tur: str, df: pd.DataFrame) -> str | None:
    """Veri beklenenden eskiyse uyarı metni döner."""
    son = df.index[-1]
    gun = (pd.Timestamp.now() - son).days
    sinir = {"TEFAS Fon": 5, "BIST Hisse": 4, "Yurt Dışı": 4}.get(tur, 3)
    if gun > sinir:
        return f"Dikkat: son veri {son:%d.%m.%Y} tarihli ({gun} gün önce). Kaynak güncellenmemiş olabilir."
    return None


def bist_temel(sembol: str) -> dict:
    import borsapy as bp

    t = bp.Ticker(sembol.strip().upper())
    fi = t.fast_info
    alanlar = {
        "Son fiyat": "last_price",
        "Piyasa değeri": "market_cap",
        "F/K": "pe_ratio",
        "PD/DD": "pb_ratio",
        "52 hafta en yüksek": "year_high",
        "52 hafta en düşük": "year_low",
        "Halka açıklık %": "free_float",
        "Yabancı oranı %": "foreign_ratio",
    }
    sonuc = {}
    for ad, anahtar in alanlar.items():
        try:
            sonuc[ad] = fi[anahtar]
        except Exception:
            sonuc[ad] = None
    return sonuc


def bist_gelir_tablosu(sembol: str) -> pd.DataFrame:
    import borsapy as bp

    return bp.Ticker(sembol.strip().upper()).quarterly_income_stmt


def guvenli_url(url) -> str:
    """Sadece http/https bağlantılarına izin verir (javascript: vb. tıklanabilir bağlantı olamaz)."""
    u = str(url or "").strip()
    return u if u.lower().startswith(("https://", "http://")) else ""


def bist_haberler(sembol: str):
    import borsapy as bp

    df = bp.Ticker(sembol.strip().upper()).news
    if isinstance(df, pd.DataFrame) and "URL" in df.columns:
        df = df.assign(URL=df["URL"].map(guvenli_url))
    return df


def fon_bilgi(kod: str) -> dict:
    import tefas

    return _dene(f"TEFAS bilgi {kod}", lambda: tefas.bilgi(kod))


def fon_karsilastir(kodlar: list[str]) -> dict:
    import tefas

    return tefas.karsilastir([k.strip().upper() for k in kodlar if k.strip()][:10])


# ---------- veri kaynakları (her ekranda gösterilir) ----------
KAYNAK = {
    "BIST Hisse": "Fiyat: TradingView (Borsa İstanbul verisi, ücretsiz katmanda ~15 dk gecikmeli) · borsapy kütüphanesi",
    "TEFAS Fon": "Fiyat ve fon bilgisi: TEFAS – tefas.gov.tr (günde bir fiyat) · borsapy kütüphanesi",
    "Döviz / Altın": "Kur ve altın: doviz.com / canlidoviz.com / TradingView · borsapy kütüphanesi",
    "Kripto (TL)": "Kripto: BtcTurk borsası (api.btcturk.com) · borsapy kütüphanesi",
    "Yurt Dışı": "Fiyat: Yahoo Finance (finance.yahoo.com) · yfinance kütüphanesi",
}
KAYNAK_TEMEL = "F/K, PD/DD, piyasa değeri: İş Yatırım (isyatirim.com.tr) · halka açıklık/yabancı oranı: İş Yatırım / KAP"
KAYNAK_GELIR = "Gelir tablosu: İş Yatırım (isyatirim.com.tr), şirketlerin KAP'a verdiği finansal tablolardan"
KAYNAK_KAP = "Bildirimler: KAP – Kamuyu Aydınlatma Platformu (kap.org.tr), resmî kaynak"
KAYNAK_ANALIST = "Hedef fiyat ve tavsiye: İş Yatırım · analist sayıları: hedeffiyat.com.tr"
KAYNAK_HABER = "Haber ve yorum yazıları: Google Haberler RSS (news.google.com); her satırda yazının yayımlandığı site gösterilir"

KAYNAK_LISTESI = [
    ("BIST hisse fiyatları", "TradingView", "https://tr.tradingview.com", "~15 dk gecikmeli"),
    ("Şirket oranları, finansal tablolar, analist hedef fiyatı", "İş Yatırım", "https://www.isyatirim.com.tr", "Bilanço dönemlerinde güncellenir"),
    ("Şirket bildirimleri (KAP)", "Kamuyu Aydınlatma Platformu", "https://www.kap.org.tr", "Anlık, resmî"),
    ("Analist tavsiye sayıları", "hedeffiyat.com.tr", "https://www.hedeffiyat.com.tr", "Raporlar geldikçe"),
    ("Yatırım fonları", "TEFAS", "https://www.tefas.gov.tr", "Günlük"),
    ("Döviz ve altın", "doviz.com / canlidoviz.com / TradingView", "https://www.doviz.com", "Gün içi"),
    ("Kripto (TL)", "BtcTurk", "https://www.btcturk.com", "Anlık"),
    ("Yurt dışı hisse ve kripto (USD)", "Yahoo Finance", "https://finance.yahoo.com", "Borsasına göre gecikmeli"),
    ("Hisse haber ve yorum yazıları", "Google Haberler", "https://news.google.com", "Yayımlandıkça"),
]


def kaynak(tur: str) -> str:
    return KAYNAK.get(tur, "")


def bist_analist(sembol: str) -> dict:
    import borsapy as bp

    t = bp.Ticker(sembol.strip().upper())
    sonuc = {}
    try:
        sonuc["tavsiye"] = dict(t.recommendations)
    except Exception as e:
        sonuc["tavsiye_hata"] = str(e)
    try:
        sonuc["ozet"] = dict(t.recommendations_summary)
    except Exception as e:
        sonuc["ozet_hata"] = str(e)
    return sonuc


def google_haberler(arama: str, adet: int = 25) -> pd.DataFrame:
    """Google Haberler RSS: başlık, yayımlayan site, zaman, bağlantı."""
    import urllib.parse
    import urllib.request
    import xml.etree.ElementTree as ET
    from email.utils import parsedate_to_datetime

    url = ("https://news.google.com/rss/search?q=" + urllib.parse.quote(arama)
           + "&hl=tr&gl=TR&ceid=TR:tr")
    istek = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(istek, timeout=15) as yanit:
        ham = yanit.read(5_000_000)
        if b"<!DOCTYPE" in ham.upper() or b"<!ENTITY" in ham.upper():
            raise ValueError("Haber akışı beklenmeyen XML yapısı içeriyor; güvenlik için okunmadı.")
        kok = ET.fromstring(ham)
    satirlar = []
    for item in kok.iter("item"):
        kaynak_el = item.find("source")
        site = kaynak_el.text if kaynak_el is not None else ""
        baslik = item.findtext("title", "")
        if site and baslik.endswith(" - " + site):
            baslik = baslik[: -len(" - " + site)]
        try:
            zaman = parsedate_to_datetime(item.findtext("pubDate", "")).astimezone(
                __import__("zoneinfo").ZoneInfo("Europe/Istanbul")).replace(tzinfo=None)
        except Exception:
            zaman = None
        satirlar.append({"Zaman": zaman, "Nerede yazıldı": site, "Başlık": baslik,
                         "Bağlantı": guvenli_url(item.findtext("link", ""))})
        if len(satirlar) >= adet:
            break
    df = pd.DataFrame(satirlar, columns=["Zaman", "Nerede yazıldı", "Başlık", "Bağlantı"])
    return df.sort_values("Zaman", ascending=False, na_position="last")


def yorum_sayfalari(sembol: str) -> list[tuple[str, str]]:
    """Yatırımcı yorumlarının yazıldığı sayfalar (tarayıcıda açılır)."""
    import urllib.parse as up

    s = sembol.strip().upper()
    return [
        ("Investing.com – hisse sayfası ve yorumlar", f"https://tr.investing.com/search/?q={up.quote(s)}"),
        ("X (Twitter) – canlı paylaşımlar", f"https://x.com/search?q={up.quote('$' + s)}&f=live"),
        ("Ekşi Sözlük", f"https://eksisozluk.com/?q={up.quote(s)}"),
        ("TradingView – fikirler", f"https://tr.tradingview.com/symbols/BIST-{s}/ideas/"),
        ("Reddit", f"https://www.reddit.com/search/?q={up.quote(s + ' hisse')}&sort=new"),
    ]


# ---------- haber kaynağı güvenilirliği ----------
# Tanınmış, editoryal denetimi olan haber kuruluşları ve resmî kurumlar.
# Listede olmayan siteler "Doğrulanmamış" olarak işaretlenir (yanlış demek değildir, kontrol edilmemiştir).
RESMI = ["kap.org.tr", "kap", "borsa istanbul", "spk", "tcmb", "merkez bankası"]
TANINMIS = [
    "anadolu ajansı", "aa", "bloomberg ht", "bloomberght", "bloomberg", "reuters", "dünya", "dunya",
    "ekonomim", "habertürk", "haberturk", "ntv", "cnbc-e", "cnbce", "hürriyet", "hurriyet", "milliyet",
    "sabah", "sözcü", "sozcu", "cumhuriyet", "bbc", "dw", "euronews", "trt haber", "foreks", "matriks",
    "forinvest", "para analiz", "paraanaliz", "investing.com", "tr.investing.com", "bigpara",
    "ekonomi gazetesi", "ekonomigazetesi", "karar", "t24", "gazete oksijen", "oksijen", "yeni şafak",
    "türkiye gazetesi", "fintables", "iş yatırım", "midas", "en para", "dünya gazetesi",
]


def haber_guveni(site: str) -> str:
    s = (site or "").strip().lower()
    if any(s == r or s.startswith(r + " ") or r in s for r in RESMI if len(r) > 3) or s == "kap":
        return "✅ Resmî"
    if any(s == t or t in s for t in TANINMIS if len(t) > 2) or s in ("aa", "dw", "ntv", "bbc"):
        return "🟢 Tanınmış haber kuruluşu"
    return "⚠️ Doğrulanmamış site"


_eski_google = google_haberler


def google_haberler(arama: str, adet: int = 30) -> pd.DataFrame:
    df = _dene("Google Haberler", lambda: _eski_google(arama, adet))
    df.insert(2, "Güven", df["Nerede yazıldı"].map(haber_guveni))
    return df


# ---------- popüler listeler ve toplu tarama ----------
POPULER_HISSE_YEDEK = ["AKBNK", "ASELS", "BIMAS", "EKGYS", "ENKAI", "EREGL", "FROTO", "GARAN", "ISCTR", "KCHOL",
                       "KRDMD", "MGROS", "PETKM", "PGSUS", "SAHOL", "SASA", "SISE", "TCELL", "THYAO", "TOASO",
                       "TTKOM", "TUPRS", "VAKBN", "YKBNK", "AEFES", "TAVHL", "ASTOR", "HALKB"]
SECENEK = {
    "Döviz / Altın": ["USD", "EUR", "GBP", "gram-altin", "ons-altin", "gumus", "BRENT"],
    "Kripto (TL)": ["BTCTRY", "ETHTRY", "SOLTRY", "XRPTRY", "AVAXTRY", "USDTTRY"],
    "Yurt Dışı": ["AAPL", "NVDA", "MSFT", "AMZN", "GOOGL", "TSLA", "META", "^GSPC", "BTC-USD"],
}


def populer_hisseler() -> tuple[list[str], str]:
    """BIST 30 endeksindeki hisseler; ulaşılamazsa sabit büyük şirketler listesi."""
    try:
        import borsapy as bp

        liste = _dene("BIST30 listesi", lambda: list(bp.Index("XU030").component_symbols), 1)
        if liste:
            return sorted(liste), "BIST 30 endeksi (Borsa İstanbul, TradingView üzerinden)"
    except Exception:
        pass
    return POPULER_HISSE_YEDEK, "Sabit liste: Borsa İstanbul'un büyük şirketleri (BIST 30 listesine ulaşılamadı)"


def populer_fonlar(adet: int = 25) -> pd.DataFrame:
    """Son 1 yılda en çok kazandıran TEFAS yatırım fonları.

    TEFAS'ın yeni sistemi toplu listede yatırımcı sayısı vermiyor; bu yüzden sıralama 1 yıllık getiriye göre.
    """
    import tefas

    df = _dene("TEFAS fon listesi", lambda: tefas.tum_getiriler("YAT"))
    if df is None or df.empty:
        raise ValueError("TEFAS fon listesi alınamadı.")
    df = df.dropna(subset=["return_1y"]).sort_values("return_1y", ascending=False).head(adet).reset_index(drop=True)
    df.attrs["siralama"] = "son 1 yılda en çok kazandıran fonlar"
    return df


def toplu_gecmis(semboller: list[str], donem: str = "1y") -> dict[str, pd.DataFrame]:
    """Birçok BIST hissesinin günlük geçmişini tek seferde çeker."""
    import borsapy as bp

    sonuc: dict[str, pd.DataFrame] = {}
    try:
        tum = _dene("BIST toplu", lambda: bp.download(semboller, period=donem, interval="1d",
                                                       group_by="ticker", progress=False))
        for s in semboller:
            try:
                sonuc[s] = _duzelt(tum[s].dropna(how="all"))
            except Exception:
                pass
    except Exception:
        pass
    eksik = [s for s in semboller if s not in sonuc]
    if eksik:  # eksik kalanları tek tek ama paralel çek
        for s, v in paralel({s: (lambda s=s: gecmis("BIST Hisse", s, donem)) for s in eksik}).items():
            if isinstance(v, Exception):
                log.warning("tarama %s: %s", s, v)
            else:
                sonuc[s] = v
    return sonuc


# ---------- arama ----------
def tum_hisseler() -> pd.DataFrame:
    """Borsa İstanbul'daki bütün şirketler (kod + ad)."""
    import borsapy as bp

    df = _dene("BIST şirket listesi", bp.companies)
    return df[["ticker", "name"]].dropna().drop_duplicates("ticker").sort_values("ticker").reset_index(drop=True)


def fon_ara(sorgu: str, adet: int = 30) -> list[dict]:
    import tefas

    return _dene("TEFAS fon arama", lambda: tefas.ara(sorgu, adet))


# ---------- karşılaştırma ölçütleri (portföy karnesi) ----------
def endeks_gecmis(kod: str = "XU100", donem: str = "5y") -> pd.DataFrame:
    import borsapy as bp

    try:
        return _etiketle(_dene(f"Endeks {kod}", lambda: _duzelt(bp.Index(kod).history(period=donem))),
                         "TradingView (Borsa İstanbul endeksi)")
    except Exception:
        return _etiketle(_dene(f"Endeks yedek {kod}", lambda: _yf(kod + ".IS", donem)),
                         "Yahoo Finance (YEDEK kaynak)", yedek=True)


def politika_faizi() -> float | None:
    """TCMB politika faizi (yıllık %)."""
    import borsapy as bp

    try:
        return float(_dene("TCMB politika faizi", bp.policy_rate, 1))
    except Exception:
        return None


KAYNAK_LISTESI.append(("Politika faizi (mevduat karşılaştırması)", "TCMB", "https://www.tcmb.gov.tr", "Karar günlerinde"))


def endeks_uyeleri(kod: str) -> list[str]:
    import borsapy as bp

    if kod == "XU030":
        return populer_hisseler()[0]
    return sorted(_dene(f"{kod} üyeleri", lambda: list(bp.Index(kod).component_symbols), 1))


# ---------- hafif bellek içi önbellek (Streamlit dışı, iş parçacıklarında da çalışır) ----------
_TTL_DEPO: dict = {}


def _ttl_onbellek(saniye: int):
    import functools

    def sar(fn):
        @functools.wraps(fn)
        def ic(*a):
            anahtar = (fn.__name__, a)
            simdi = time.time()
            if anahtar in _TTL_DEPO and simdi - _TTL_DEPO[anahtar][0] < saniye:
                return _TTL_DEPO[anahtar][1]
            deger = fn(*a)
            _TTL_DEPO[anahtar] = (simdi, deger)
            return deger
        return ic
    return sar


@_ttl_onbellek(3600)
def onceki_kapanis(tur: str, sembol: str) -> float | None:
    """Dünkü kapanış: gün içinde değişmez, saatte bir tazelenmesi yeter."""
    kapanis = gecmis(tur, sembol, "1mo" if tur == "TEFAS Fon" else "5d")["Close"].dropna()
    bugun = pd.Timestamp.now().normalize()
    onceki = kapanis[kapanis.index < bugun]
    return float(onceki.iloc[-1]) if len(onceki) else (float(kapanis.iloc[-2]) if len(kapanis) > 1 else None)


politika_faizi = _ttl_onbellek(86400)(politika_faizi)


def paralel(isler: dict, en_fazla: int = 8) -> dict:
    """{ad: fonksiyon} işlerini aynı anda çalıştırır; her sonuç ya değer ya da Exception'dır."""
    from concurrent.futures import ThreadPoolExecutor

    def calistir(fn):
        try:
            return fn()
        except Exception as e:
            return e

    with ThreadPoolExecutor(max_workers=min(en_fazla, max(1, len(isler)))) as havuz:
        gelecek = {ad: havuz.submit(calistir, fn) for ad, fn in isler.items()}
        return {ad: g.result() for ad, g in gelecek.items()}


# ---------- doğruluk testi: bağımsız kaynaklarla çapraz kontrol ----------
def referans_fiyat(tur: str, sembol: str) -> tuple[float, str]:
    """Bizim kaynağımızdan BAĞIMSIZ bir kaynaktan (Yahoo Finance / TEFAS özet) güncel fiyat."""
    import yfinance as yf

    s = sembol.strip()
    def son(kod):
        h = yf.Ticker(kod).history(period="5d", interval="1d")["Close"].dropna()
        if h.empty:
            raise ValueError(f"Yahoo'da {kod} verisi yok")
        return float(h.iloc[-1])
    if tur == "BIST Hisse":
        return son(s.upper() + ".IS"), "Yahoo Finance"
    if tur == "Döviz / Altın":
        if s == "gram-altin":
            return son("GC=F") * son("USDTRY=X") / 31.1035, "Yahoo Finance (ons altın × USD/TRY ÷ 31,1035)"
        if s.upper() in _YF_FX:
            return son(_YF_FX[s.upper()]), "Yahoo Finance"
    if tur == "Kripto (TL)":
        return son(s.upper().replace("TRY", "-TRY")), "Yahoo Finance"
    if tur == "TEFAS Fon":
        import tefas

        return float(tefas.bilgi(s)["price"]), "TEFAS fon bilgi kartı (aynı kurum, farklı servis)"
    raise ValueError("Bu tür için bağımsız kaynak yok")


def tv_gostergeler(sembol: str) -> dict:
    """TradingView'in hesapladığı gösterge değerleri (kendi hesaplarımı kontrol için)."""
    import borsapy as bp

    t = bp.Ticker(sembol.strip().upper()).ta_signals("1d")
    v = {**(t.get("oscillators", {}).get("values") or {}), **(t.get("moving_averages", {}).get("values") or {})}
    return {"RSI (14)": v.get("RSI"), "MACD": v.get("MACD.macd"), "SMA20": v.get("SMA20"), "SMA50": v.get("SMA50"),
            "SMA200": v.get("SMA200"), "_tavsiye": (t.get("summary") or {}).get("recommendation")}


# ---------- disk önbelleği: yavaş değişen listeler uygulama kapanıp açılınca da hazır olsun ----------
def _disk_onbellek(saniye: int):
    """Sonucu JSON olarak diske yazar (pickle kullanılmaz: dosyadan kod çalıştırılamaz)."""
    import functools
    import hashlib
    import io
    import json

    klasor = Path(__file__).parent / "kayitlar" / "onbellek"

    def yaz(deger):
        if isinstance(deger, pd.DataFrame):
            return {"tur": "df", "v": deger.to_json(orient="split", force_ascii=False)}
        if isinstance(deger, tuple):
            return {"tur": "tuple", "v": [yaz(x) for x in deger]}
        return {"tur": "json", "v": deger}

    def oku(k):
        if k["tur"] == "df":
            return pd.read_json(io.StringIO(k["v"]), orient="split")
        if k["tur"] == "tuple":
            return tuple(oku(x) for x in k["v"])
        return k["v"]

    def sar(fn):
        @functools.wraps(fn)
        def ic(*a):
            ad = hashlib.sha256(repr((fn.__name__, a)).encode()).hexdigest()[:16]
            yol = klasor / f"{fn.__name__}_{ad}.json"
            try:
                if yol.exists() and time.time() - yol.stat().st_mtime < saniye:
                    return oku(json.loads(yol.read_text(encoding="utf-8")))
            except Exception:
                pass
            deger = fn(*a)
            try:
                klasor.mkdir(parents=True, exist_ok=True)
                yol.write_text(json.dumps(yaz(deger), ensure_ascii=False), encoding="utf-8")
            except Exception:
                pass
            return deger
        return ic
    return sar


tum_hisseler = _disk_onbellek(86400)(tum_hisseler)          # şirket listesi: günde bir
populer_hisseler = _disk_onbellek(86400)(populer_hisseler)  # BIST 30 üyeleri: günde bir
endeks_uyeleri = _disk_onbellek(86400)(endeks_uyeleri)      # endeks üyeleri: günde bir
