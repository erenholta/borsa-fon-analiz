# Yazar: erenholta (github.com/erenholta) · 2026 · Tüm hakları saklıdır.
"""Borsa & Fon Analiz – şahsi kullanım için analiz uygulaması.

Çalıştırma: baslat.bat (Windows) ya da
    python -m streamlit run app.py --server.address 0.0.0.0
Alım-satım yapmaz; sadece veriyi ve göstergeleri gösterir.
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

import time

import analiz
from bayat import hizli, temizle as bayat_temizle
import bildirim
import tarama
import veri

KLASOR = Path(__file__).parent / "kayitlar"
KLASOR.mkdir(exist_ok=True)
PORTFOY = KLASOR / "portfoy.csv"
ALARM = KLASOR / "alarmlar.csv"
IZLEME = KLASOR / "izleme.csv"

# Dönem: (veri süresi, mum aralığı, son kaç mum gösterilsin)
DONEM_SECENEK = {
    "1 Saat": ("1d", "1m", 60), "1 Gün": ("1d", "5m", None), "1 Hafta": ("5d", "30m", None),
    "1 Ay": ("1mo", "1d", None), "3 Ay": ("3mo", "1d", None), "6 Ay": ("6mo", "1d", None),
    "1 Yıl": ("1y", "1d", None), "2 Yıl": ("2y", "1d", None), "5 Yıl": ("5y", "1d", None),
}
DONEMLER = {k: v[0] for k, v in DONEM_SECENEK.items() if v[1] == "1d"}  # fon grafiği için (günlük)

st.set_page_config(page_title="Borsa & Fon Analiz", page_icon="📈", layout="wide")
st.markdown("""<style>
#MainMenu, header [data-testid="stToolbar"], [data-testid="stDecoration"], [data-testid="stStatusWidget"],
[data-testid="stAppDeployButton"], footer {display: none !important; visibility: hidden !important;}
header[data-testid="stHeader"] {background: transparent; height: 0;}
.block-container {padding-top: 1.2rem;}
.stale-element, [data-stale="true"], .element-container[data-stale="true"] {opacity: 1 !important; transition: none !important;}
</style>""", unsafe_allow_html=True)


# ---------- telefon erişimi: ağa açıkken kod sorulur ----------
@st.cache_resource
def _giris_sayaci():
    return {"hata": 0, "kilit": 0.0}


_ERISIM_KODU = __import__("os").environ.get("BA_ERISIM_KODU", "")
if _ERISIM_KODU and not st.session_state.get("_girdi"):
    import hmac

    _sayac = _giris_sayaci()
    st.title("🔒 Borsa & Fon Analiz")
    if __import__("time").time() < _sayac["kilit"]:
        st.error("Çok fazla hatalı deneme. 5 dakika sonra tekrar dene.")
        st.stop()
    _girilen = st.text_input("Erişim kodu (bilgisayardaki pencerede yazıyor)", type="password")
    if _girilen:
        if hmac.compare_digest(_girilen.strip().encode(), _ERISIM_KODU.encode()):
            _sayac["hata"] = 0
            st.session_state["_girdi"] = True
            st.rerun()
        _sayac["hata"] += 1
        if _sayac["hata"] >= 5:
            _sayac["hata"] = 0
            _sayac["kilit"] = __import__("time").time() + 300
        st.error("Kod yanlış.")
    st.stop()


# ---------- önbellekli veri ----------
YENILEME_SN = 30  # fiyatlar 30 saniyede bir tazelenir; fonlar günde bir fiyatlandığı için saatte bir


@hizli(YENILEME_SN, max_entries=100)
def _gecmis_canli(tur, sembol, donem, aralik="1d"):
    return veri.gecmis(tur, sembol, donem, aralik)


@hizli(3600, max_entries=100)
def _gecmis_fon(tur, sembol, donem, aralik="1d"):
    return veri.gecmis(tur, sembol, donem, aralik)


@hizli(300, max_entries=100)
def _gecmis_gunluk(tur, sembol, donem, aralik="1d"):
    return veri.gecmis(tur, sembol, donem, aralik)


def gecmis(tur, sembol, donem, aralik="1d"):
    if tur == "TEFAS Fon":
        return _gecmis_fon(tur, sembol, donem, aralik)
    if aralik == "1d" and donem not in ("1d", "5d", "1mo"):
        return _gecmis_gunluk(tur, sembol, donem, aralik)  # uzun dönem günlük mumlar: 5 dakikada bir yeter
    return _gecmis_canli(tur, sembol, donem, aralik)


@hizli(3600)
def populer_hisseler():
    return veri.populer_hisseler()


@hizli(3600)
def populer_fonlar():
    return veri.populer_fonlar()


@hizli(300, max_entries=5)
def toplu_gecmis(semboller):
    return veri.toplu_gecmis(list(semboller))


@hizli(3600)
def _gecmis_gunluk_endeks(kod):
    return veri.endeks_gecmis(kod, "5y")


@hizli(YENILEME_SN)
def piyasa_ozet(satirlar):
    """İzleme listesindeki her varlığı paralel çeker."""
    from concurrent.futures import ThreadPoolExecutor

    def tek(tur_sembol):
        t, sm = tur_sembol
        try:
            fiyat = veri.son_fiyat(t, sm)
            onceki = veri.onceki_kapanis(t, sm)
            return t, sm, fiyat, (fiyat / onceki - 1) * 100 if onceki else None, None
        except Exception as e:
            return t, sm, None, None, str(e)

    with ThreadPoolExecutor(max_workers=8) as havuz:
        return list(havuz.map(tek, satirlar))


@hizli(300, max_entries=40)
def gunluk_paket(tur, sembol):
    """5 yıllık günlük veri + göstergeler + vade görünümü + sinyal karnesi; bir kez çekilip her yerde kullanılır."""
    ham = veri.gecmis(tur, sembol, "5y", "1d")
    g = analiz.gostergeler(ham)
    g.attrs.update(ham.attrs)
    return {"g": g, "vade": analiz.vade_gorunumu(g), "karne": analiz.sinyal_karnesi(g, (5, 10, 20, 60, 120))}


@hizli(YENILEME_SN, max_entries=40)
def gun_ici(tur, sembol):
    return analiz.gostergeler(veri.gecmis(tur, sembol, "1d", "5m"))


@hizli(300, max_entries=40)
def bist_ek(sembol):
    """Temel veriler, analist, KAP ve haberleri paralel çeker."""
    s = sembol.strip().upper()
    sonuc = veri.paralel({
        "temel": lambda: veri.bist_temel(s),
        "analist": lambda: veri.bist_analist(s),
        "kap": lambda: veri.bist_haberler(s),
        "haber": lambda: veri.google_haberler(f"{s} hisse"),
    })
    return {k: (v if not isinstance(v, Exception) else str(v) or type(v).__name__) for k, v in sonuc.items()}


@hizli(300)
def kap_haberleri(sembol):
    return veri.bist_haberler(sembol)


@hizli(86400)
def gelir_tablosu(sembol):
    return veri.bist_gelir_tablosu(sembol)


@hizli(YENILEME_SN)
def fiyatlar(ciftler):
    """Birden çok varlığın güncel fiyatını aynı anda çeker."""
    sonuc = veri.paralel({c: (lambda c=c: veri.son_fiyat(*c)) for c in ciftler})
    return {c: (None if isinstance(v, Exception) else v) for c, v in sonuc.items()}


@hizli(300, max_entries=5)
def populer_hisse_tablosu(semboller):
    veriler = veri.toplu_gecmis(list(semboller))
    satir = []
    for sm, df in veriler.items():
        try:
            g = analiz.gostergeler(df)
            v = analiz.vade_gorunumu(g)
            satir.append({"Sembol": sm, "Fiyat": round(float(g["Close"].iloc[-1]), 2),
                          "1 Hafta %": analiz.getiri(g["Close"], 5), "1 Ay %": analiz.getiri(g["Close"], 21),
                          "1 Yıl %": analiz.getiri(g["Close"], 252), "Kısa vade": v["kisa"], "Uzun vade": v["uzun"]})
        except Exception:
            pass
    return pd.DataFrame(satir)


def on_yukle(tur, sembol, donem_secimi):
    """Analiz sayfasının ihtiyaç duyacağı her şeyi paralel olarak önbelleğe çeker.
    Sayfa sonra bunları sırayla ister ama hepsi zaten hazırdır: toplam bekleme = en uzun tek istek."""
    from concurrent.futures import ThreadPoolExecutor

    from streamlit.runtime.scriptrunner import add_script_run_ctx, get_script_run_ctx

    donem, aralik, _ = donem_secimi
    isler = [lambda: gunluk_paket(tur, sembol)]
    if not (aralik == "1d" and tur != "TEFAS Fon") and (donem, aralik) != ("1d", "5m"):
        isler.append(lambda: gecmis(tur, sembol, donem, aralik))
    if tur != "TEFAS Fon":
        isler.append(lambda: gun_ici(tur, sembol))
    if tur == "BIST Hisse":
        bist_ek.bekletmeden(sembol)  # temel/analist/KAP/haber arka planda gelir; grafik onları beklemez
    ctx = get_script_run_ctx()

    def calistir(fn):
        add_script_run_ctx(ctx=ctx)  # önbelleğin bu çalıştırmaya bağlı kalması için
        try:
            fn()
        except Exception:
            pass  # hatayı asıl kullanıldığı yerde gösteririz

    with ThreadPoolExecutor(max_workers=len(isler)) as havuz:
        list(havuz.map(calistir, isler))


@st.fragment(run_every=2)
def ek_bekle(sembol):
    """Temel veri, analist, KAP ve haberler arka planda gelirken sayfanın geri kalanı beklemez; gelince bölüm dolar."""
    if bist_ek.bekletmeden(sembol) is not None:
        st.rerun()
    st.info("⏳ Temel veriler, analist görüşleri, KAP bildirimleri ve haberler yükleniyor… "
            "Grafik ve analiz hazır; bu bölüm gelince kendiliğinden dolacak.")


class _Bekliyor(Exception):
    """Veri arka planda hazırlanıyor; sayfanın geri kalanı normal devam eder."""


@st.fragment(run_every=2)
def populer_bekle(semboller):
    if populer_hisse_tablosu.bekletmeden(semboller) is not None:
        st.rerun()
    st.info(f"⏳ {len(semboller)} hisse taranıyor… Bu sırada başka sayfaya geçebilirsin; liste hazır olunca burada görünecek.")


def kalici_toggle(etiket: str, anahtar: str, **kw) -> bool:
    """Sayfa değiştirip dönünce kapanmayan anahtar (Streamlit görünmeyen düğmelerin durumunu unutur)."""
    deger = st.toggle(etiket, value=st.session_state.get("_k_" + anahtar, False), key=anahtar, **kw)
    st.session_state["_k_" + anahtar] = deger
    return deger


DIGER = "✏️ Diğer (kendim yazacağım)"


@hizli(86400)
def tum_hisseler():
    return veri.tum_hisseler()


@hizli(3600)
def fon_ara(sorgu):
    return veri.fon_ara(sorgu)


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


def sembol_sec(tur: str, kutu, anahtar: str) -> str:
    """Hisse: bütün BIST içinde kod/ad ile arama. Fon: TEFAS'ta ad/kod arama. Diğerleri: liste + elle yazma."""
    if tur == "BIST Hisse":
        tum = pd.DataFrame({"ticker": [], "name": []})
        pop = set()
        try:
            tum = tum_hisseler()
            pop = set(populer_hisseler()[0])
            etiket = [("⭐ " if t in pop else "") + f"{t} – {tr_baslik(n)}" for t, n in zip(tum["ticker"], tum["name"])]
            etiket = sorted(etiket, key=lambda x: (not x.startswith("⭐"), x.lstrip("⭐ ")))
        except Exception:
            etiket = [f"⭐ {t}" for t in populer_hisseler()[0]]
        etiket.append(DIGER)
        varsayilan = next((i for i, e in enumerate(etiket) if e.lstrip("⭐ ").startswith("THYAO")), 0)
        anahtar_ = anahtar + tur
        eski_ = st.session_state.get(anahtar_, "")
        if anahtar_ not in st.session_state or (" – " in str(eski_) and eski_ not in etiket):
            st.session_state[anahtar_] = etiket[varsayilan]
        # index=None → kutunun içinde ✕ (temizle) düğmesi çıkar; ilk değer yukarıda atanır.
        # listede yoksa Enter ile serbest arama
        secim = kutu.selectbox("Hisse ara (kod veya şirket adı yaz)", etiket, index=None, key=anahtar_,
                               placeholder="Hisse kodu ya da şirket adı yaz…", accept_new_options=True,
                               help="Kutudaki ✕ ile temizleyip yaz: ör. 'garanti', 'yatırım' ya da 'GARAN'. "
                                    "Listede görünmezse yazıp Enter'a bas. ⭐ = BIST 30.")
        if secim is None:
            return ""
        if secim == DIGER:
            return kutu.text_input("Hisse kodu", "THYAO", key=anahtar + tur + "_yaz")
        if secim not in etiket:  # kullanıcı serbest yazıp Enter'a bastı
            bulunan = hisse_bul(secim, tum, pop) if len(tum) else None
            if bulunan:
                kutu.caption(f"🔎 '{secim}' → **{bulunan}**")
                return bulunan
            kutu.warning(f"'{secim}' ile eşleşen hisse bulunamadı; kod olarak denenecek.")
            return secim.strip().upper()
        return secim.lstrip("⭐ ").split(" – ")[0]

    if tur == "TEFAS Fon":
        sorgu = kutu.text_input("Fon ara (ad veya kod)", "", key=anahtar + "fon_ara",
                                placeholder="ör. teknoloji, altın, AAK…")
        try:
            if sorgu.strip():
                bulunan = fon_ara(sorgu.strip())
                secenek = [f"{f['fund_code']} – {str(f.get('name', ''))[:50]}" for f in bulunan]
            else:
                pf = populer_fonlar()
                secenek = [f"⭐ {r.fund_code} – {str(r.name)[:50]}" for r in pf.itertuples()]
        except Exception as e:
            kutu.caption(f"Fon listesi alınamadı: {e}")
            secenek = []
        secenek.append(DIGER)
        anahtar_ = anahtar + tur
        if anahtar_ not in st.session_state or st.session_state[anahtar_] not in secenek + [None]:
            st.session_state[anahtar_] = secenek[0]
        secim = kutu.selectbox("Fon seç", secenek, index=None, key=anahtar_, placeholder="Fon seç…")
        if secim is None:
            return ""
        if secim == DIGER:
            return kutu.text_input("Fon kodu", veri.ORNEK[tur], key=anahtar + tur + "_yaz")
        return secim.lstrip("⭐ ").split(" – ")[0]

    secenekler = list(veri.SECENEK.get(tur, [])) + [DIGER]
    anahtar_ = anahtar + tur
    if anahtar_ not in st.session_state or st.session_state[anahtar_] not in secenekler + [None]:
        st.session_state[anahtar_] = secenekler[0]
    secim = kutu.selectbox("Sembol", secenekler, index=None, key=anahtar_, placeholder="Sembol seç…")
    if secim is None:
        return ""
    if secim == DIGER:
        return kutu.text_input("Sembolü yaz", veri.ORNEK[tur], help=veri.IPUCU[tur], key=anahtar + tur + "_yaz")
    return secim


@hizli(YENILEME_SN)
def _son_canli(tur, sembol):
    return veri.son_fiyat(tur, sembol)


@hizli(3600)
def _son_fon(tur, sembol):
    return veri.son_fiyat(tur, sembol)


def son_fiyat(tur, sembol):
    return (_son_fon if tur == "TEFAS Fon" else _son_canli)(tur, sembol)


@hizli(3600)
def bist_temel(sembol):
    return veri.bist_temel(sembol)


@hizli(3600)
def analist(sembol):
    return veri.bist_analist(sembol)


@hizli(600)
def haberler(arama):
    return veri.google_haberler(arama)


@hizli(3600)
def fon_karsilastir(kodlar):
    return veri.fon_karsilastir(list(kodlar))


def _isit():
    """Uygulama açılınca diğer sayfaların verisini arka planda hazırlar; ilk ziyaret de beklemesiz olur."""
    for is_ in (lambda: populer_hisse_tablosu(tuple(populer_hisseler()[0])),
                lambda: fon_karsilastir(tuple(populer_fonlar()["fund_code"].head(3).tolist())),
                tum_hisseler):
        try:
            is_()
        except Exception:  # ısınma başarısızsa sayfa açılınca normal yolla çekilir
            pass


@st.cache_resource(show_spinner=False)
def _isitmayi_baslat():
    import threading
    threading.Thread(target=_isit, daemon=True, name="isit").start()
    return True


def tablo_oku(yol: Path, sutunlar: list[str], ornek: list[list] | None = None) -> pd.DataFrame:
    if yol.exists():
        try:
            return pd.read_csv(yol)
        except Exception:
            pass
    return pd.DataFrame(ornek or [], columns=sutunlar)


def sayi(x, ondalik=2):
    try:
        return f"{float(x):,.{ondalik}f}".replace(",", "X").replace(".", ",").replace("X", ".")
    except Exception:
        return "—"


def _seyrelt(d: pd.DataFrame, en_fazla: int = 600) -> pd.DataFrame:
    """Çok uzun dönemlerde (2-5 yıl) günlük mumları haftalığa çevirir: tarayıcı 5 kat daha az nokta çizer.
    Göstergeler günlük veriden hesaplanmış olarak kalır; sadece çizim seyrelir."""
    if len(d) <= en_fazla:
        return d
    kural = {c: "last" for c in d.columns}
    kural.update({k: v for k, v in {"Open": "first", "High": "max", "Low": "min", "Close": "last",
                                    "Volume": "sum"}.items() if k in d.columns})
    h = d.resample("W-FRI").agg(kural).dropna(subset=["Close"])
    h.attrs.update(d.attrs)
    return h


def grafik(d: pd.DataFrame, baslik: str) -> go.Figure:
    d = _seyrelt(d)
    fig = make_subplots(rows=3, cols=1, shared_xaxes=True, row_heights=[0.6, 0.2, 0.2],
                        vertical_spacing=0.03, subplot_titles=(baslik, "RSI (14)", "MACD"))
    if {"Open", "High", "Low"}.issubset(d.columns) and d["Open"].notna().any():
        fig.add_trace(go.Candlestick(x=d.index, open=d["Open"], high=d["High"], low=d["Low"],
                                     close=d["Close"], name="Fiyat"), row=1, col=1)
    else:
        fig.add_trace(go.Scattergl(x=d.index, y=d["Close"], name="Fiyat", line=dict(width=2)), row=1, col=1)
    for ad, renk in (("SMA20", "#f2a900"), ("SMA50", "#1f77b4"), ("SMA200", "#9467bd")):
        if d[ad].notna().any():
            fig.add_trace(go.Scattergl(x=d.index, y=d[ad], name=ad, line=dict(width=1, color=renk)), row=1, col=1)
    fig.add_trace(go.Scattergl(x=d.index, y=d["BB_Ust"], name="Bollinger üst",
                             line=dict(width=1, dash="dot", color="gray")), row=1, col=1)
    fig.add_trace(go.Scattergl(x=d.index, y=d["BB_Alt"], name="Bollinger alt",
                             line=dict(width=1, dash="dot", color="gray")), row=1, col=1)
    fig.add_trace(go.Scattergl(x=d.index, y=d["RSI"], name="RSI", line=dict(color="#d62728")), row=2, col=1)
    fig.add_hline(y=70, line_dash="dash", line_color="gray", row=2, col=1)
    fig.add_hline(y=30, line_dash="dash", line_color="gray", row=2, col=1)
    fig.add_trace(go.Bar(x=d.index, y=d["MACD_Hist"], name="MACD hist", marker_color="#999"), row=3, col=1)
    fig.add_trace(go.Scattergl(x=d.index, y=d["MACD"], name="MACD", line=dict(color="#1f77b4")), row=3, col=1)
    fig.add_trace(go.Scattergl(x=d.index, y=d["MACD_Sinyal"], name="Sinyal", line=dict(color="#ff7f0e")), row=3, col=1)
    fig.update_layout(height=720, xaxis_rangeslider_visible=False, margin=dict(l=10, r=10, t=40, b=10),
                      legend=dict(orientation="h", y=1.08))
    return fig


@st.cache_data(ttl=300, max_entries=30, show_spinner=False)
def grafik_hazir(d: pd.DataFrame, baslik: str) -> go.Figure:
    """Aynı veri için grafiği tekrar tekrar kurmaz."""
    return grafik(d, baslik)


def karar_kutusu(s: dict):
    renk = {"ALINIR": "green", "ALINMAZ": "red", "NÖTR": "orange"}.get(s["karar"], "gray")
    st.markdown(f"### Teknik görünüm: :{renk}[{s['karar']}]  (puan {s['puan']:+d})")
    for p, metin in s.get("detay", []):
        isaret = "🟢" if p > 0 else ("🔴" if p < 0 else "⚪")
        st.write(f"{isaret} {metin}")
    st.caption("Bu sonuç göstergelerin basit kurallarla yorumudur; tavsiye değildir, karar senindir.")


# ---------- üst bar ----------
import time as _zaman

_BASLANGIC = _zaman.perf_counter()
st.title("📈 Borsa & Fon Analiz")
SAYFALAR = ["🌍 Piyasa", "⭐ Popüler", "🔎 Analiz", "📊 Fon Karşılaştır", "💼 Portföy", "🔔 Alarmlar",
            "🧪 Doğruluk", "📡 Veri Kaynakları"]


def _sayfa_koru():
    # seçili düğmeye tekrar basılırsa önceki sayfada kal
    if st.session_state.get("sayfa") is None:
        st.session_state["sayfa"] = st.session_state.get("_son_sayfa", "🌍 Piyasa")


if "sayfa" not in st.session_state:
    st.session_state["sayfa"] = "🌍 Piyasa"
sayfa = st.segmented_control("Sayfa", SAYFALAR, label_visibility="collapsed", key="sayfa",
                             on_change=_sayfa_koru) or st.session_state.get("_son_sayfa", "🌍 Piyasa")
st.session_state["_son_sayfa"] = sayfa
_bekci_yeri = st.container()  # alarm uyarısı her sayfada en üstte görünsün
# Her sayfanın içeriği kendi anahtarlı kutusunda: sayfa değişince eski sayfa anında kalkar, yeni sayfa boş zeminde yüklenir.
_no = SAYFALAR.index(sayfa)
# Sayfa değişince eski sayfanın görüntüsü yeni sayfa hazırlanırken ekranda takılı kalmasın: bu stil çalışmanın
# en başında gönderilir, böylece eski sayfanın kutusu anında gizlenir.
st.html(f"<style>div[class*='st-key-govde_']:not(.st-key-govde_{_no}) {{display:none !important;}}</style>")
# her sayfanın ayrı kutusu var, geçişte eski sayfa hemen gizlenir
_govde = [st.container(key=f"govde_{i}") for i in range(len(SAYFALAR))][_no]
_govde.__enter__()
_yukleniyor = st.empty()
_yukleniyor.caption(f"⏳ {sayfa} yükleniyor…")
SURUM = "10.12 · 14:20"
with st.sidebar:
    st.markdown("### ⚙️")
    st.caption(f"Sürüm {SURUM}")
    if st.button("🔄 Verileri şimdi yenile", help="Önbelleği temizler ve her şeyi kaynaklardan yeniden çeker."):
        st.cache_data.clear()
        veri._TTL_DEPO.clear()
        bayat_temizle()
        st.rerun()

if sayfa == "⭐ Popüler":
    st.caption("Popüler hisse ve fonların kısa vade (gün–hafta) ve uzun vade (ay–yıl) görünümü. "
               "🟢 Olumlu = göstergeler yükselişi destekliyor; kâr garantisi değildir.")
    ne = st.radio("Liste", ["BIST hisseleri", "TEFAS fonları"], horizontal=True)
    filtre = st.selectbox("Göster", ["Hepsi", "Kısa vadede olumlu", "Uzun vadede olumlu",
                                      "Kısa ve uzun vadede olumlu", "Olumsuz olanlar"])
    try:
        if ne == "BIST hisseleri":
            semboller, liste_kaynak = populer_hisseler()
            tablo = populer_hisse_tablosu.bekletmeden(tuple(semboller))
            if tablo is None:  # ilk açılışta arka planda hazırlanır; sayfa donmaz
                populer_bekle(tuple(semboller))
                raise _Bekliyor
            kaynak_metni = f"Liste: {liste_kaynak} · Fiyat: {veri.kaynak('BIST Hisse').split(' · ')[0]}"
        else:
            pf = populer_fonlar()
            tablo = pd.DataFrame([{
                "Kod": r.get("fund_code"), "Ad": r.get("name"),
                "1 Ay %": r.get("return_1m"), "3 Ay %": r.get("return_3m"), "1 Yıl %": r.get("return_1y"),
                "Kısa vade": analiz.fon_vade_gorunumu(r.get("return_1m"), r.get("return_3m"), None, None)[0],
                "Uzun vade": analiz.fon_vade_gorunumu(None, None, r.get("return_6m"), r.get("return_1y"))[1],
            } for r in pf.to_dict("records")])
            kaynak_metni = (f"Liste ve getiriler: TEFAS (tefas.gov.tr), {pf.attrs.get('siralama', '')}. "
                            "Fonlarda görünüm 1-3 aylık (kısa) ve 6-12 aylık (uzun) getirilerden hesaplanır.")
        if not tablo.empty:
            if filtre == "Kısa vadede olumlu":
                tablo = tablo[tablo["Kısa vade"].str.contains("Olumlu")]
            elif filtre == "Uzun vadede olumlu":
                tablo = tablo[tablo["Uzun vade"].str.contains("Olumlu")]
            elif filtre == "Kısa ve uzun vadede olumlu":
                tablo = tablo[tablo["Kısa vade"].str.contains("Olumlu") & tablo["Uzun vade"].str.contains("Olumlu")]
            elif filtre == "Olumsuz olanlar":
                tablo = tablo[tablo["Kısa vade"].str.contains("Olumsuz") | tablo["Uzun vade"].str.contains("Olumsuz")]
            st.dataframe(tablo.round(1), width="stretch", hide_index=True)
        else:
            st.info("Liste boş geldi.")
        st.caption(f"📡 Kaynak: {kaynak_metni} · Görünümler bu uygulamada hesaplanır.")
    except _Bekliyor:
        pass
    except Exception as e:
        st.error(f"Popüler liste alınamadı: {e}")

@st.cache_data(ttl=120, show_spinner=False)
def dogruluk_testi(kontroller):
    """Kontrolleri paralel çalıştırır: hesaplanan değer / bağımsız kaynak."""
    TOL = {"BIST Hisse": 1.0, "Döviz / Altın": 0.5, "Kripto (TL)": 1.0, "TEFAS Fon": 0.1}

    def fiyat_kontrol(tur, sm):
        biz = veri.son_fiyat(tur, sm)
        ref, ref_kaynak = veri.referans_fiyat(tur, sm)
        tol = 1.5 if sm == "gram-altin" else TOL.get(tur, 1.0)
        f = analiz.fark_yuzde(biz, ref)
        return [{"Varlık": sm, "Ölçüm": "Fiyat", "Bizim": biz, "Bizim kaynak": veri.kaynak(tur).split(" · ")[0],
                 "Referans": ref, "Referans kaynak": ref_kaynak, "Fark %": f, "Durum": analiz.durum_etiketi(f, tol)}]

    def gosterge_kontrol(sm):
        g = analiz.gostergeler(veri.gecmis("BIST Hisse", sm, "2y", "1d")).iloc[-1]
        tv = veri.tv_gostergeler(sm)
        satir = []
        for ad, bizim_ad, tol in (("RSI (14)", "RSI", 3.0), ("SMA20", "SMA20", 0.5), ("SMA50", "SMA50", 0.5),
                                  ("SMA200", "SMA200", 0.5), ("MACD", "MACD", 10.0)):
            f = analiz.fark_yuzde(g[bizim_ad], tv.get(ad))
            satir.append({"Varlık": sm, "Ölçüm": ad, "Bizim": g[bizim_ad], "Bizim kaynak": "Bu uygulamanın hesabı",
                          "Referans": tv.get(ad), "Referans kaynak": "TradingView'in kendi hesabı",
                          "Fark %": f, "Durum": analiz.durum_etiketi(f, tol)})
        return satir

    isler = {}
    for tur, sm in kontroller:
        isler[("f", tur, sm)] = (lambda t=tur, x=sm: fiyat_kontrol(t, x))
        if tur == "BIST Hisse":
            isler[("g", tur, sm)] = (lambda x=sm: gosterge_kontrol(x))
    satirlar = []
    for (tip, tur, sm), sonuc in veri.paralel(isler).items():
        if isinstance(sonuc, Exception):
            satirlar.append({"Varlık": sm, "Ölçüm": "Fiyat" if tip == "f" else "Göstergeler", "Bizim": None,
                             "Bizim kaynak": "", "Referans": None, "Referans kaynak": "", "Fark %": None,
                             "Durum": f"⚪ Karşılaştırılamadı: {str(sonuc)[:60]}"})
        else:
            satirlar.extend(sonuc)
    return pd.DataFrame(satirlar), pd.Timestamp.now().strftime("%d.%m.%Y %H:%M:%S")


if sayfa == "🧪 Doğruluk":
    st.subheader("🧪 Doğruluk testi – bizim verilerimiz bağımsız kaynaklarla tutuyor mu?")
    st.caption("Fiyatlar Yahoo Finance ile, hesapladığımız göstergeler TradingView'in kendi hesaplarıyla karşılaştırılır. "
               "Kaynaklar farklı gecikmelerle güncellendiği için küçük farklar normaldir.")
    VARSAYILAN = [("BIST Hisse", "THYAO"), ("BIST Hisse", "GARAN"), ("BIST Hisse", "ASELS"), ("BIST Hisse", "ENERY"),
                  ("BIST Hisse", "AHGAZ"), ("Döviz / Altın", "USD"), ("Döviz / Altın", "EUR"),
                  ("Döviz / Altın", "gram-altin"), ("Kripto (TL)", "BTCTRY"), ("TEFAS Fon", "TTE")]
    ek = st.text_input("Eklemek istediğin BIST hisseleri (virgülle)", "", key="dogruluk_ek")
    kontroller = VARSAYILAN + [("BIST Hisse", k.strip().upper()) for k in ek.split(",") if k.strip()]
    if st.button("🧪 Testi çalıştır", type="primary") or st.session_state.get("_dogruluk_calisti"):
        st.session_state["_dogruluk_calisti"] = True
        with st.spinner(f"{len(kontroller)} varlık kontrol ediliyor…"):
            tablo, zaman = dogruluk_testi(tuple(kontroller))
        sayilan = tablo[~tablo["Durum"].str.startswith("⚪")]
        dogru = int(sayilan["Durum"].str.startswith("✅").sum())
        kucuk = int(sayilan["Durum"].str.startswith("🟡").sum())
        buyuk = int(sayilan["Durum"].str.startswith("🔴").sum())
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Doğruluk puanı", f"%{dogru / max(len(sayilan), 1) * 100:.0f}", help="Tolerans içindeki kontrollerin oranı")
        m2.metric("✅ Doğru", dogru)
        m3.metric("🟡 Küçük fark", kucuk)
        m4.metric("🔴 Büyük fark", buyuk)
        st.dataframe(tablo.round(4), width="stretch", hide_index=True)
        st.caption(f"Test zamanı: {zaman}. Tolerans: BIST fiyatı %1, döviz %0,5, gram altın %1,5 (hesaplama ve makas farkı), "
                   "kripto %1, fon %0,1; RSI %3, ortalamalar %0,5, MACD %10 (küçük sayılarda oransal fark büyür). "
                   "Fiyat farkının olağan sebebi kaynakların farklı dakikalarda güncellenmesidir.")
    st.divider()
    st.subheader("📊 Rakiplerle karşılaştırma (kendi değerlendirmem)")
    st.dataframe(pd.DataFrame([
        ["Grafik ve teknik göstergeler", "✅", "✅ (çok daha gelişmiş)", "✅", "◐"],
        ["Gecikmesiz BIST fiyatı (ücretsiz)", "❌ ~15 dk", "❌ gecikmeli", "❌ gecikmeli", "❌"],
        ["TEFAS fon karşılaştırma", "✅", "❌", "◐", "✅"],
        ["Bilanço ve temel analiz", "◐ oranlar + gelir tablosu", "◐", "✅", "✅ (en kapsamlı)"],
        ["KAP bildirimleri", "✅", "❌", "❌", "?"],
        ["Yatırımcı yorumları", "❌ sadece bağlantı", "✅ fikirler", "✅", "❌"],
        ["Sinyallerin geçmiş başarısı (karne)", "✅ otomatik", "◐ kendin kodlarsan", "❌", "❌"],
        ["Her verinin kaynağını gösterme", "✅", "◐", "❌", "◐"],
        ["Haber kaynağı güven etiketi", "✅", "❌", "❌", "❌"],
        ["Portföy karnesi (BIST100/dolar/altın/mevduat)", "✅", "❌", "◐", "?"],
        ["Telefona bildirim", "❌ sadece bilgisayar", "✅", "✅", "?"],
        ["Mobil uygulama", "◐ Wi-Fi'de tarayıcı", "✅", "✅", "✅"],
        ["Verin sadece sende kalır", "✅", "❌ hesap gerekir", "❌ hesap gerekir", "❌ hesap gerekir"],
        ["Puanım (kendi kullanımıma göre, 10 üzerinden)", "7", "8", "7", "7"],
    ], columns=["Özellik", "Bizim uygulama", "TradingView", "Investing", "Fintables"]), width="stretch", hide_index=True)
    st.caption("✅ var · ◐ kısmen · ❌ yok · ? emin değilim. Rakip özellikleri benim bilgime dayanır ve değişebilir; "
               "ücretli paketlerde daha fazlası olabilir.")

if sayfa == "📡 Veri Kaynakları":
    st.subheader("Veriler nereden geliyor?")
    st.dataframe(pd.DataFrame(veri.KAYNAK_LISTESI, columns=["Veri", "Kaynak", "Adres", "Güncellik"]),
                 width="stretch", hide_index=True,
                 column_config={"Adres": st.column_config.LinkColumn("Adres")})
    st.caption("Bu uygulama verileri bu kaynaklardan okur ve göstergeleri kendisi hesaplar. "
               "Hiçbir veriyi değiştirmez, alım-satım yapmaz.")

# ---------- Piyasa ----------
# ---------- arka plan bekçisi: hangi sayfada olursan ol alarmları ve KAP'ı izler ----------
@st.fragment(run_every=60)
def bekci():
    import time as _t

    durum = bildirim.durum_oku()
    _ilk = repr(durum)
    durum.setdefault("alarm", {})
    durum.setdefault("kap", {})
    tetikli = []
    try:
        alarmlar = pd.read_csv(ALARM).dropna() if ALARM.exists() else pd.DataFrame()
    except Exception:
        alarmlar = pd.DataFrame()
    for _, r in alarmlar.iterrows():
        anahtar = f"{r['Tür']}|{r['Sembol']}|{r['Koşul']}|{r['Fiyat']}"
        # fiyatı beklemeden önbellekteki değeri kullan, yoksa arka planda çek
        f = (_son_fon if r["Tür"] == "TEFAS Fon" else _son_canli).bekletmeden(r["Tür"], r["Sembol"])
        if f is None:
            continue
        oldu = f > r["Fiyat"] if r["Koşul"] == "üstüne çıkarsa" else f < r["Fiyat"]
        if oldu:
            metin = f"{r['Sembol']} {sayi(f)} → {r['Koşul']} {sayi(r['Fiyat'])}"
            tetikli.append(metin)
            if not durum["alarm"].get(anahtar):  # sadece ilk tetiklenmede bildir
                durum["alarm"][anahtar] = True
                st.toast("🔔 " + metin)
                bildirim.windows_bildirim("🔔 Fiyat alarmı", metin)
        else:
            durum["alarm"][anahtar] = False  # koşul bozulunca yeniden kurulur

    # KAP: portföydeki BIST hisseleri için 5 dakikada bir yeni bildirim kontrolü
    if True:  # KAP listesi 5 dk önbellekli ve arka planda çekilir; sayfa geçişi beklemez
        try:
            pf_ = pd.read_csv(PORTFOY) if PORTFOY.exists() else pd.DataFrame()
            hisseler = sorted(set(pf_.loc[pf_["Tür"] == "BIST Hisse", "Sembol"].dropna().str.upper())) if len(pf_) else []
        except Exception:
            hisseler = []
        for h in hisseler:
            try:
                kap = kap_haberleri.bekletmeden(h)
                if kap is None:
                    continue
                kayitlar_ = kap.to_dict("records") if isinstance(kap, pd.DataFrame) else []
            except Exception:
                continue  # KAP'a ulaşılamazsa bekçi durmaz, bir sonraki turda tekrar dener
            gorulen = set(durum["kap"].get(h, []))
            yeni = [r for r in kayitlar_ if r.get("URL") and r["URL"] not in gorulen]
            if gorulen:  # ilk açılışta eski bildirimleri yığmamak için sadece kaydet
                for r in yeni[:3]:
                    st.toast(f"📢 {h} KAP: {r.get('Title', '')}")
                    bildirim.windows_bildirim(f"📢 {h} – yeni KAP bildirimi", str(r.get("Title", "")))
            durum["kap"][h] = list(gorulen | {r["URL"] for r in yeni})[-200:]
    if repr(durum) != _ilk:
        bildirim.durum_yaz(durum)
    for _kod, _is in list(tarama.ISLER.items()):
        if _is["durum"] == "çalışıyor" and sayfa != "🔎 Analiz":
            st.caption(f"🏆 Fırsat taraması arka planda sürüyor ({_is['asama']}).")
    if tetikli:
        st.error("🔔 Aktif alarm: " + " · ".join(tetikli))


with _bekci_yeri:
    bekci()

if sayfa == "🌍 Piyasa":
    izleme = tablo_oku(IZLEME, ["Tür", "Sembol"], [
        ["Döviz / Altın", "USD"], ["Döviz / Altın", "EUR"], ["Döviz / Altın", "gram-altin"],
        ["Kripto (TL)", "BTCTRY"], ["BIST Hisse", "THYAO"], ["TEFAS Fon", "TTE"]])

    @st.fragment(run_every=YENILEME_SN)
    def piyasa_paneli():
        st.caption(f"Her {YENILEME_SN} saniyede kendini yeniler. BIST ücretsiz veride ~15 dk gecikmeli, fonlar günlüktür.")
        satirlar = tuple((r["Tür"], r["Sembol"]) for _, r in izleme.dropna().iterrows())
        kolonlar = st.columns(3)
        for i, (tur_, sembol_, fiyat, degisim, hata) in enumerate(piyasa_ozet(satirlar)):
            with kolonlar[i % 3]:
                if hata:
                    st.metric(sembol_, "—", help=hata)
                else:
                    st.metric(sembol_, sayi(fiyat, 4 if fiyat < 10 else 2),
                              None if degisim is None else f"{degisim:+.2f}%")
                st.caption(f"📡 {veri.kaynak(tur_).split(' · ')[0]}")

    piyasa_paneli()
    with st.expander("İzleme listesini düzenle"):
        yeni = st.data_editor(izleme, num_rows="dynamic", width="stretch", key="izleme_ed",
                              column_config={"Tür": st.column_config.SelectboxColumn(options=veri.TURLER, required=True)})
        if st.button("İzleme listesini kaydet"):
            yeni.dropna().to_csv(IZLEME, index=False)
            st.success("Kaydedildi.")
            st.rerun()

# ---------- Analiz ----------
@st.cache_data(ttl=3600, show_spinner=False)
def firsat_taramasi(endeks):
    uyeler = veri.endeks_uyeleri(endeks)
    veriler = veri.toplu_gecmis(uyeler, "5y")
    sonuc = analiz.firsat_taramasi(veriler)
    sonuc["taranan"] = len(veriler)
    sonuc["zaman"] = pd.Timestamp.now().strftime("%d.%m.%Y %H:%M")
    return sonuc


@st.fragment(run_every=2)
def tarama_ilerleme(kod):
    """Tarama sürerken ilerlemeyi gösterir; bitince sayfayı bir kez yeniler."""
    is_ = tarama.durum(kod) or {}
    if is_.get("durum") != "çalışıyor":
        st.rerun()
    oran = min(is_["ilerleme"] / max(is_["toplam"], 1), 1.0)
    st.progress(oran, text=f"{is_['asama']} … %{oran * 100:.0f} · {time.time() - is_['baslangic']:.0f} sn")
    st.caption("Sayfa değiştirebilirsin: tarama arka planda sürer, bitince Windows bildirimi gelir. "
               "Sadece uygulamayı kapatırsan durur.")


@st.fragment
def firsat_bolumu():
    """Fırsat taraması: arka planda çalışır, sayfa değişse de durmaz."""
    if not kalici_toggle("🏆 Fırsat taraması – teknik sinyal + geçmiş başarı + analist beklentisi", "firsat_ac"):
        return
    secenek_ = ["BIST 30 (hızlı)", "BIST 100 (2-4 dk sürebilir)"]
    evren = st.radio("Taranacak hisseler", secenek_, horizontal=True, key="firsat_evren",
                     index=secenek_.index(st.session_state.get("_k_evren", secenek_[0])))
    st.session_state["_k_evren"] = evren
    kod = "XU030" if evren.startswith("BIST 30") else "XU100"
    is_ = tarama.durum(kod)
    if is_ is None:
        tarama.baslat(kod)
        is_ = tarama.durum(kod)
    if is_["durum"] == "çalışıyor":
        tarama_ilerleme(kod)
        return
    if is_["durum"] == "hata":
        st.error(f"Tarama yapılamadı: {is_['hata']}")
        if st.button("Tekrar dene", key="tarama_tekrar"):
            tarama.baslat(kod)
            st.rerun(scope="fragment")
        return

    sonuc = is_["sonuc"]
    dakika = (time.time() - is_["bitis"]) / 60
    u1, u2 = st.columns([4, 1])
    u1.caption(f"{sonuc['taranan']} hisse tarandı · {dakika:.0f} dk önce · 📡 Kaynak: fiyat – TradingView (5 yıl günlük), "
               f"analist – İş Yatırım (tavsiye, hedef fiyat) ve hedeffiyat.com.tr (analist sayıları)")
    if u2.button("🔄 Yeniden tara", key="tarama_yenile"):
        tarama.baslat(kod)
        st.rerun(scope="fragment")

    sek_a, sek_k, sek_u = st.tabs(["📈 Analist beklentisi (bütün hisseler)", "⚡ Kısa vade (1 hafta – 1 ay)",
                                    "🌱 Uzun vade (3 – 6 ay)"])
    with sek_a:
        tb = sonuc["hepsi"].copy()
        if tb.empty:
            st.info("Sonuç yok.")
        else:
            f1, f2, f3 = st.columns([1.4, 1, 1])
            siralama = f1.selectbox("Sırala", ["Analist potansiyeli %", "Geçmişte tutma (kısa) %",
                                               "Geçmişte tutma (uzun) %", "1 Yıl %"], key="tarama_sirala")
            if f2.checkbox("Sadece analistlerin AL dediği", key="tarama_al"):
                tb = tb[tb["Analist tavsiyesi"].astype(str).str.upper().str.startswith("AL")]
            if f3.checkbox("Sadece teknik ALINIR", key="tarama_teknik"):
                tb = tb[tb["Teknik görünüm"] == "ALINIR"]
            tb = tb.sort_values(siralama, ascending=False, na_position="last")
            st.dataframe(tb, width="stretch", hide_index=True)
            st.caption("Analist potansiyeli = analistlerin hedef fiyatının bugünkü fiyata göre uzaklığı. "
                       "Bu bir **beklentidir**; analist hedefleri sık sık tutmaz ve güncellenir.")
    for sekme, anahtar in ((sek_k, "kisa"), (sek_u, "uzun")):
        with sekme:
            tb = sonuc[anahtar]
            if tb.empty:
                st.info("Şu an bu şartları sağlayan hisse yok: kurallar güçlü bir fırsat görmüyor. Bu da bir bilgidir.")
            else:
                st.dataframe(tb, width="stretch", hide_index=True)
                st.caption("Şu an teknik olarak ALINIR diyen ve bu sinyalin geçmişte rastgele bir günden en az 5 puan "
                           "daha iyi tuttuğu hisseler; geçmişte tutma oranına göre sıralı.")
    st.warning("**Kesin kâr diye bir şey yoktur** – ne bizim sinyalimiz ne de analist hedefleri garanti verir. "
               "Bu tablo karar vermene yardım eden bilgileri bir araya getirir; işlem masrafı ve vergi dahil değildir, "
               "karar senindir.")


if sayfa == "🔎 Analiz":
    firsat_yeri = st.container()  # tarama en son çalışır ama burada (üstte) görünür
    k1, k2, k3 = st.columns([1.2, 1.2, 1])
    tur = k1.selectbox("Piyasa", veri.TURLER)
    sembol = sembol_sec(tur, k2, "analiz")
    donem_ad = k3.selectbox("Dönem", list(DONEM_SECENEK), index=6)
    if not sembol:
        st.info("🔎 Yukarıdaki kutuya bir hisse kodu ya da şirket adı yazıp seç.")
    elif st.session_state.get("_on_yuklendi") != (tur, sembol, donem_ad):
        on_yukle(tur, sembol, DONEM_SECENEK[donem_ad])  # sadece seçim değişince; tekrar çalıştırmalarda boşuna değil
        st.session_state["_on_yuklendi"] = (tur, sembol, donem_ad)
    if sembol:
        try:
            with st.spinner("Veri çekiliyor…"):
                donem, aralik, son_n = DONEM_SECENEK[donem_ad]
                paket = gunluk_paket(tur, sembol)  # 5 yıllık günlük veri tek sefer
                if aralik == "1d" and tur != "TEFAS Fon":
                    gun_say = {"1mo": 21, "3mo": 63, "6mo": 126, "1y": 252, "2y": 504, "5y": 1260}[donem]
                    d = paket["g"].tail(gun_say).copy()  # göstergeler 5 yıllık veriden: 200 günlük ortalama baştan dolu
                    d.attrs.update(paket["g"].attrs)
                else:
                    # "1 Gün" grafiği, özet bölümündeki gün içi veriyle aynıdır: ikinci kez çekmeyiz
                    ham = gun_ici(tur, sembol) if (donem, aralik) == ("1d", "5m") and tur != "TEFAS Fon" \
                        else gecmis(tur, sembol, donem, aralik)
                    if son_n:
                        ham = ham.tail(son_n)
                    d = analiz.gostergeler(ham)
                    d.attrs.update(ham.attrs)
                vade = paket["vade"]
            s = analiz.sinyal(d)
            sol, sag = st.columns([3, 1])
            with sol:
                st.plotly_chart(grafik_hazir(d, f"{sembol.upper()} – {tur}"), width="stretch")
                kullanilan = d.attrs.get("kaynak", veri.kaynak(tur))
                st.caption(f"📡 Kaynak: {kullanilan} · Son veri: {d.index[-1]:%d.%m.%Y %H:%M} · "
                           "Göstergeler (ortalamalar, RSI, MACD, Bollinger) bu uygulamada hesaplanır.")
                if d.attrs.get("yedek"):
                    st.warning("Ana veri kaynağına ulaşılamadı; şu an YEDEK kaynaktan (Yahoo Finance) gösteriliyor.")
                uyari = veri.tazelik(tur, d)
                if uyari:
                    st.warning(uyari)
                if kalici_toggle("📋 Sinyal karnesi – bu kurallar geçmişte bu varlıkta ne kadar tuttu?", "karne_ac"):
                    try:
                        uzun = paket["g"]
                        karne = paket["karne"]
                        if karne.empty:
                            st.info("Karne için en az ~1 yıllık günlük veri gerekir.")
                        else:
                            st.dataframe(karne, width="stretch", hide_index=True)
                            r = karne[(karne["Sinyal"] == "ALINIR") & (karne["Sonraki"] == "20 iş günü")].iloc[0]
                            if r["Sinyal günü"] and r["Tutma oranı %"] is not None:
                                fark = r["Tutma oranı %"] - r["Rastgele günde yükselme %"]
                                yorum = ("rastgele bir günde almaktan **belirgin şekilde iyi**" if fark >= 5 else
                                         "rastgele bir günde almaktan **kötü**" if fark <= -5 else
                                         "rastgele bir günde almaktan **farksız**")
                                st.markdown(f"Bu varlıkta 'ALINIR' denen günlerden 20 iş günü sonra fiyat "
                                            f"%{r['Tutma oranı %']:.0f} oranında yükselmiş; bu {yorum} "
                                            f"(rastgele gün: %{r['Rastgele günde yükselme %']:.0f}).")
                            st.caption(f"{uzun.index[0]:%d.%m.%Y} – {uzun.index[-1]:%d.%m.%Y} arası günlük veriyle, "
                                       "işlem masrafı hariç hesaplandı. Geçmiş, geleceğin garantisi değildir. "
                                       f"📡 Kaynak: {uzun.attrs.get('kaynak', veri.kaynak(tur))}")
                    except Exception as e:
                        st.info(f"Karne hesaplanamadı: {e}")
            with sag:
                if d.attrs.get("not"):
                    st.info(d.attrs["not"])
                st.markdown("### Vade görünümü")
                st.markdown(f"**Kısa vade** (gün–hafta): {vade['kisa']}")
                for n in vade["kisa_neden"]:
                    st.caption("• " + n)
                st.markdown(f"**Uzun vade** (ay–yıl): {vade['uzun']}")
                for n in vade["uzun_neden"]:
                    st.caption("• " + n)
                st.caption("Vade görünümü günlük verilerden hesaplanır. 🟢 Olumlu = göstergeler yükselişi destekliyor; "
                           "kâr garantisi değildir.")
                st.divider()
                st.caption(f"Aşağıdaki karar seçili dönemin ({donem_ad}) grafiğine göredir.")
                karar_kutusu(s)
                st.divider()
                c = d["Close"]
                for ad, gun in (("1 hafta", 5), ("1 ay", 21), ("3 ay", 63), ("1 yıl", 252)):
                    g = analiz.getiri(c, gun)
                    st.write(f"**{ad}:** {'—' if g is None else f'{g:+.1f}%'}")
                for ad, deger in analiz.risk_ozet(c).items():
                    st.write(f"**{ad}:** {deger}")

            if tur == "BIST Hisse":
                st.subheader("Temel analiz")
                ek = bist_ek.bekletmeden(sembol)
                if ek is None:
                    ek_bekle(sembol)
                else:
                    try:
                        tm = ek["temel"]
                        if isinstance(tm, str):
                            raise RuntimeError(tm)
                        cols = st.columns(4)
                        for i, (ad, deger) in enumerate(tm.items()):
                            cols[i % 4].metric(ad, sayi(deger, 2) if deger is not None else "—")
                    except Exception as e:
                        st.info(f"Temel veriler alınamadı: {e}")
                    st.caption(f"📡 Kaynak: {veri.KAYNAK_TEMEL}")
                    if kalici_toggle("Çeyreklik gelir tablosunu göster", "gelir_ac"):
                        try:
                            st.dataframe(gelir_tablosu(sembol), width="stretch")
                        except Exception as e:
                            st.info(f"Gelir tablosu alınamadı: {e}")
                        st.caption(f"📡 Kaynak: {veri.KAYNAK_GELIR}")
                    with st.expander("Analist görüşleri"):
                        try:
                            an = ek["analist"]
                            if isinstance(an, str):
                                raise RuntimeError(an)
                            tv = an.get("tavsiye") or {}
                            if tv:
                                a1, a2, a3 = st.columns(3)
                                a1.metric("Tavsiye", str(tv.get("recommendation", "—")))
                                a2.metric("Hedef fiyat", sayi(tv.get("target_price")))
                                a3.metric("Potansiyel %", sayi(tv.get("upside_potential"), 1))
                            oz = an.get("ozet") or {}
                            if oz:
                                st.write("Analist dağılımı: " + ", ".join(
                                    f"{ad} {oz.get(k, 0)}" for k, ad in (("strongBuy", "Güçlü al"), ("buy", "Al"),
                                                                         ("hold", "Tut"), ("sell", "Sat"), ("strongSell", "Güçlü sat"))))
                            if not tv and not oz:
                                st.info("Analist verisi bulunamadı.")
                        except Exception as e:
                            st.info(f"Analist verisi alınamadı: {e}")
                        st.caption(f"📡 Kaynak: {veri.KAYNAK_ANALIST}")
                    with st.expander("KAP bildirimleri"):
                        try:
                            kap = ek["kap"]
                            if isinstance(kap, str):
                                raise RuntimeError(kap)
                            st.dataframe(kap, width="stretch", hide_index=True,
                                         column_config={"URL": st.column_config.LinkColumn("Bağlantı", display_text="KAP'ta aç")})
                        except Exception as e:
                            st.info(f"Bildirimler alınamadı: {e}")
                        st.caption(f"📡 Kaynak: {veri.KAYNAK_KAP}")

                    st.subheader("💬 Yorumlar ve haberler")
                    st.caption("Biz yorum yazmıyoruz; başkalarının bu hisse hakkında yazdıklarını, nerede ve ne zaman "
                               "yazıldığıyla birlikte gösteriyoruz.")
                    try:
                        hb = ek["haber"]
                        if isinstance(hb, str):
                            raise RuntimeError(hb)
                        hb = hb.copy()
                        if hb.empty:
                            st.info("Bu hisse için yazı bulunamadı.")
                        else:
                            sadece = st.toggle("Sadece resmî ve tanınmış haber kuruluşlarını göster", value=True)
                            if sadece:
                                gizlenen = int((hb["Güven"] == "⚠️ Doğrulanmamış site").sum())
                                hb = hb[hb["Güven"] != "⚠️ Doğrulanmamış site"]
                                if gizlenen:
                                    st.caption(f"{gizlenen} yazı doğrulanmamış sitelerden geldiği için gizlendi.")
                            hb["Zaman"] = pd.to_datetime(hb["Zaman"]).dt.strftime("%d.%m.%Y %H:%M")
                            st.dataframe(hb, width="stretch", hide_index=True,
                                         column_config={"Bağlantı": st.column_config.LinkColumn("Bağlantı", display_text="Yazıyı aç")})
                    except Exception as e:
                        st.info(f"Yazılar alınamadı: {e}")
                    st.caption(f"📡 Kaynak: {veri.KAYNAK_HABER}. Güven sütunu: ✅ resmî kurum, 🟢 tanınmış haber "
                               "kuruluşu, ⚠️ listemizde olmayan site (yanlış demek değildir, kontrol edilmemiştir).")
                    st.markdown("**Yatırımcı yorum sayfaları** (tarayıcıda açılır):")
                    st.markdown("  ·  ".join(f"[{ad}]({url})" for ad, url in veri.yorum_sayfalari(sembol)))
                    st.caption("Investing.com, X ve Ekşi yorumları uygulamanın içine çekilmez: bu sitelerin herkese açık "
                               "veri servisi yok ve otomatik toplamayı kullanım şartlarıyla yasaklıyorlar. Bu yüzden "
                               "bağlantıyla kendi sayfalarında açılır.")
            if tur == "TEFAS Fon":
                with st.expander("Fon bilgileri"):
                    try:
                        st.json(veri.fon_bilgi(sembol))
                    except Exception as e:
                        st.info(f"Fon bilgisi alınamadı: {e}")
                    st.caption(f"📡 Kaynak: {veri.kaynak('TEFAS Fon')}")
            st.divider()
            st.subheader("🧭 Özet ve yönlendirme")
            try:
                with st.spinner("Özet hazırlanıyor…"):
                    gunluk5, karne5 = paket["g"], paket["karne"]
                    gi = None
                    if tur != "TEFAS Fon":
                        try:
                            gi = gun_ici(tur, sembol)
                        except Exception:
                            gi = None
                    yon = analiz.yonlendirme(gunluk5, karne5, gi, fon=(tur == "TEFAS Fon"))
                kutu = st.container(border=True)
                for baslik, metin in yon["satirlar"]:
                    kutu.markdown(f"**{baslik}:** {metin}")
                st.caption("Bu bölüm yukarıdaki analizlerin (teknik görünüm, vade görünümü, sinyal karnesi, gün içi veri) "
                           "kurallarla çıkarılmış özetidir; yatırım tavsiyesi değildir, kâr garantisi vermez, karar senindir. "
                           f"📡 Kaynak: {gunluk5.attrs.get('kaynak', veri.kaynak(tur))}")
            except Exception as e:
                st.info(f"Özet hazırlanamadı: {e}")
        except Exception as e:
            st.error(f"Veri alınamadı: {e}")

if sayfa == "🔎 Analiz":
    with firsat_yeri:
        firsat_bolumu()

# ---------- Fon karşılaştırma ----------
if sayfa == "📊 Fon Karşılaştır":
    try:
        hazir = ", ".join(populer_fonlar()["fund_code"].head(3).tolist())
    except Exception:
        hazir = "TTE"
    kod_metni = st.text_input("Karşılaştırılacak fon kodları (virgülle, en fazla 10)", hazir,
                              help="Hazır gelenler: son 1 yılın en çok kazandıran 3 fonu. Kodu bilmiyorsan Analiz "
                                   "sayfasındaki 'Fon ara' kutusundan bulabilirsin.")
    kodlar = tuple(k.strip().upper() for k in kod_metni.split(",") if k.strip())
    if kodlar:
        try:
            with st.spinner("Fonlar karşılaştırılıyor…"):
                sonuc = fon_karsilastir(kodlar)
            if sonuc.get("bulunamayan"):
                st.warning("TEFAS'ta bulunamadı (kod yanlış ya da fon kapanmış): " + ", ".join(sonuc["bulunamayan"]))
            tablo = pd.DataFrame(sonuc.get("funds", []))
            istenen = ["fund_code", "name", "category", "risk_value", "price", "return_1m", "return_3m",
                       "return_6m", "return_ytd", "return_1y", "return_3y", "fund_size", "investor_count"]
            tablo = tablo[[c for c in istenen if c in tablo.columns]]
            st.dataframe(tablo.rename(columns={
                "fund_code": "Kod", "name": "Ad", "category": "Kategori", "risk_value": "Risk (1-7)",
                "price": "Fiyat", "return_1m": "1A %", "return_3m": "3A %", "return_6m": "6A %",
                "return_ytd": "YB %", "return_1y": "1Y %", "return_3y": "3Y %", "fund_size": "Büyüklük",
                "investor_count": "Yatırımcı"}), width="stretch", hide_index=True)
        except Exception as e:
            st.error(f"Karşılaştırma alınamadı: {e}")
        st.caption(f"📡 Kaynak: {veri.kaynak('TEFAS Fon')} · Oynaklık ve en büyük düşüş bu uygulamada hesaplanır.")

        donem_ad2 = st.selectbox("Grafik dönemi", list(DONEMLER), index=3, key="fon_donem")
        fig = go.Figure()
        ozet = []
        for kod in kodlar:
            try:
                c = gecmis("TEFAS Fon", kod, DONEMLER[donem_ad2])["Close"].dropna()
                fig.add_trace(go.Scatter(x=c.index, y=(c / c.iloc[0] - 1) * 100, name=kod))
                ozet.append({"Kod": kod, **analiz.risk_ozet(c),
                             "Dönem getirisi %": round(float(c.iloc[-1] / c.iloc[0] - 1) * 100, 1)})
            except Exception as e:
                st.warning(f"{kod}: {e}")
        fig.update_layout(height=450, yaxis_title="Getiri %", margin=dict(l=10, r=10, t=30, b=10))
        st.plotly_chart(fig, width="stretch")
        if ozet:
            st.dataframe(pd.DataFrame(ozet), width="stretch", hide_index=True)

# ---------- Portföy ----------
if sayfa == "💼 Portföy":
    st.caption("Elindeki varlıkları gir; değerler güncel fiyatla hesaplanır. Kayıt bu bilgisayarda kalır.")
    pf = tablo_oku(PORTFOY, ["Tür", "Sembol", "Adet", "Maliyet (birim)", "Alış tarihi"])
    if "Alış tarihi" not in pf.columns:
        pf["Alış tarihi"] = None
    pf["Alış tarihi"] = pd.to_datetime(pf["Alış tarihi"], errors="coerce").dt.date
    pf = st.data_editor(pf, num_rows="dynamic", width="stretch", key="pf_ed",
                        column_config={"Tür": st.column_config.SelectboxColumn(options=veri.TURLER, required=True),
                                       "Adet": st.column_config.NumberColumn(min_value=0.0, format="%.4f"),
                                       "Maliyet (birim)": st.column_config.NumberColumn(min_value=0.0, format="%.4f"),
                                       "Alış tarihi": st.column_config.DateColumn(format="DD.MM.YYYY")})
    if st.button("Portföyü kaydet"):
        pf.dropna(subset=["Tür", "Sembol"]).to_csv(PORTFOY, index=False)
        st.success("Kaydedildi.")
    satirlar = []
    gecerli = pf.dropna(subset=["Tür", "Sembol"])
    guncel = fiyatlar(tuple((r["Tür"], str(r["Sembol"]).strip()) for _, r in gecerli.iterrows()))
    for _, r in gecerli.iterrows():
        fiyat = guncel.get((r["Tür"], str(r["Sembol"]).strip()))
        adet = float(r["Adet"]) if pd.notna(r["Adet"]) else 0.0
        maliyet = float(r["Maliyet (birim)"]) if pd.notna(r["Maliyet (birim)"]) else 0.0
        if fiyat is None:
            st.warning(f"{r['Sembol']}: güncel fiyat alınamadı.")
        deger = fiyat * adet if fiyat is not None else None
        satirlar.append({"Sembol": r["Sembol"], "Tür": r["Tür"], "Güncel fiyat": fiyat, "Değer": deger,
                         "K/Z": (deger - maliyet * adet) if deger is not None and maliyet else None,
                         "K/Z %": (fiyat / maliyet - 1) * 100 if fiyat is not None and maliyet else None})
    if satirlar:
        sonuc = pd.DataFrame(satirlar)
        toplam = sonuc["Değer"].sum(skipna=True)
        toplam_kz = sonuc["K/Z"].sum(skipna=True)
        a, b = st.columns(2)
        a.metric("Toplam değer (TL, yurt dışı kendi para biriminde)", sayi(toplam))
        b.metric("Toplam kâr/zarar", sayi(toplam_kz))
        sonuc["Kaynak"] = sonuc["Tür"].map(lambda t: veri.kaynak(t).split(" · ")[0])
        st.dataframe(sonuc.round(2), width="stretch", hide_index=True)
        dagilim = sonuc.dropna(subset=["Değer"])
        if not dagilim.empty:
            st.plotly_chart(go.Figure(go.Pie(labels=dagilim["Sembol"], values=dagilim["Değer"], hole=0.4)),
                            width="stretch")

# ---------- Alarmlar ----------
if sayfa == "💼 Portföy" and kalici_toggle("📋 Portföy karnesi – bu parayı başka yere koysaydım ne olurdu?", "pkarne"):
    st.caption("Alış tarihi ve maliyeti girilmiş varlıklar için: aynı parayı aynı gün BIST 100'e, dolara, "
               "gram altına ya da mevduata koysaydın bugün ne ederdi?")
    varsayilan_faiz = veri.politika_faizi() or 40.0
    faiz = st.number_input("Mevduat için yıllık faiz % (varsayılan: TCMB politika faizi)", 0.0, 200.0,
                           float(varsayilan_faiz), 0.5)
    try:
        olcut = {
            "BIST 100": _gecmis_gunluk_endeks("XU100"),
            "Dolar": gecmis("Döviz / Altın", "USD", "5y"),
            "Gram altın": gecmis("Döviz / Altın", "gram-altin", "5y"),
        }
        satirlar = []
        bugun = pd.Timestamp.now().normalize()
        for _, r in pf.dropna(subset=["Tür", "Sembol", "Adet", "Maliyet (birim)", "Alış tarihi"]).iterrows():
            tarih = pd.Timestamp(r["Alış tarihi"])
            yatirilan = float(r["Adet"]) * float(r["Maliyet (birim)"])
            fiyat_ = fiyatlar(((r["Tür"], str(r["Sembol"]).strip()),)).get((r["Tür"], str(r["Sembol"]).strip()))
            if fiyat_ is None:
                continue
            simdi = float(r["Adet"]) * fiyat_
            satir = {"Varlık": r["Sembol"], "Alış": tarih.strftime("%d.%m.%Y"), "Yatırılan": yatirilan, "Benim": simdi}
            for ad, df in olcut.items():
                c = df["Close"].dropna()
                baslangic = c.asof(tarih) if tarih >= c.index[0] else None
                satir[ad] = yatirilan * float(c.iloc[-1]) / float(baslangic) if baslangic else None
            gun = max((bugun - tarih).days, 0)
            satir["Mevduat"] = yatirilan * (1 + faiz / 100 * gun / 365)  # basit faiz, vergi hariç
            satirlar.append(satir)
        if not satirlar:
            st.info("Karne için portföyde alış tarihi ve maliyet girilmiş satır yok. Tabloya ekleyip kaydet.")
        else:
            k = pd.DataFrame(satirlar)
            toplam = k[["Yatırılan", "Benim", "BIST 100", "Dolar", "Gram altın", "Mevduat"]].sum(min_count=1)
            st.dataframe(k.round(0), width="stretch", hide_index=True)
            fig = go.Figure(go.Bar(x=list(toplam.index[1:]), y=list(toplam.values[1:]),
                                   marker_color=["#2ca02c", "#1f77b4", "#ff7f0e", "#d4af37", "#7f7f7f"]))
            fig.add_hline(y=toplam["Yatırılan"], line_dash="dash", annotation_text="Yatırılan")
            fig.update_layout(height=380, yaxis_title="Bugünkü değer (TL)", margin=dict(l=10, r=10, t=30, b=10))
            st.plotly_chart(fig, width="stretch")
            en_iyi = toplam.drop(["Yatırılan"]).astype(float).idxmax()
            kim = "senin seçimlerin verdi" if en_iyi == "Benim" else f"{en_iyi} verirdi"
            st.markdown(f"**Sonuç:** Toplam {sayi(toplam['Yatırılan'], 0)} TL için en iyi sonucu **{kim}**. "
                        f"Senin portföyün bugün {sayi(toplam['Benim'], 0)} TL.")
        st.caption("📡 Kaynak: BIST 100 – TradingView · Dolar ve gram altın – doviz.com/canlidoviz · faiz – TCMB "
                   "(değiştirebilirsin). Mevduat basit faizle ve vergi hariç hesaplanır; temettü ve masraflar dahil değildir.")
    except Exception as e:
        st.error(f"Karne hesaplanamadı: {e}")

if sayfa == "🔔 Alarmlar":
    st.caption("Alarmlar uygulama açıkken hangi sayfada olursan ol dakikada bir kontrol edilir. Tetiklenince "
               "Windows'un sağ alt köşesinde bildirim çıkar ve üstte kırmızı uyarı görünür. Portföyündeki BIST "
               "hisseleri için yeni KAP bildirimi gelince de haber verilir.")
    if st.button("🔔 Test bildirimi gönder"):
        ok = bildirim.windows_bildirim("Borsa & Fon Analiz", "Bildirimler çalışıyor ✅")
        st.toast("Test bildirimi gönderildi." if ok else "Windows bildirimi gösterilemedi (Windows değil ya da izin kapalı).")
    al = tablo_oku(ALARM, ["Tür", "Sembol", "Koşul", "Fiyat"])
    al = st.data_editor(al, num_rows="dynamic", width="stretch", key="al_ed",
                        column_config={"Tür": st.column_config.SelectboxColumn(options=veri.TURLER, required=True),
                                       "Koşul": st.column_config.SelectboxColumn(options=["üstüne çıkarsa", "altına inerse"], required=True),
                                       "Fiyat": st.column_config.NumberColumn(min_value=0.0)})
    if st.button("Alarmları kaydet"):
        al.dropna().to_csv(ALARM, index=False)
        st.success("Kaydedildi.")

    @st.fragment(run_every=5)
    def alarm_kontrol():
        for _, r in al.dropna().iterrows():
            try:
                f = (_son_fon if r["Tür"] == "TEFAS Fon" else _son_canli).bekletmeden(r["Tür"], r["Sembol"])
                if f is None:
                    st.write(f"⏳ {r['Sembol']}: fiyat alınıyor…")
                    continue
                tetik = f > r["Fiyat"] if r["Koşul"] == "üstüne çıkarsa" else f < r["Fiyat"]
                metin = f"{r['Sembol']}: {sayi(f)} ({r['Koşul']} {sayi(r['Fiyat'])})"
                (st.error if tetik else st.write)(("🔔 TETİKLENDİ – " if tetik else "⏳ ") + metin)
            except Exception as e:
                st.warning(f"{r['Sembol']}: {e}")

    alarm_kontrol()

_yukleniyor.empty()
_govde.__exit__(None, None, None)
_isitmayi_baslat()
_toplam = _zaman.perf_counter() - _BASLANGIC
from bayat import hiz_kaydi
hiz_kaydi(f"SAYFA   {_toplam:5.1f} sn  {sayfa}")
st.caption(f"⚡ Sayfa {_toplam:.1f} sn'de hazırlandı.")
