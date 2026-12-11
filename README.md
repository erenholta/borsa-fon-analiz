# 📈 Borsa & Fon Analiz

[![testler](https://github.com/erenholta/borsa-fon-analiz/actions/workflows/testler.yml/badge.svg)](https://github.com/erenholta/borsa-fon-analiz/actions/workflows/testler.yml)

Borsa İstanbul hisseleri, TEFAS yatırım fonları, döviz/altın, kripto ve yurt dışı hisseler için kişisel analiz uygulaması.
Alım-satım yapmaz; veriyi toplar, teknik göstergeleri hesaplar ve her bilginin nereden geldiğini gösterir.

> A personal market-analysis app for Turkish stocks (BIST), mutual funds (TEFAS), FX/gold, crypto and global equities.
> Live prices refreshed every 30 s, rule-based technical outlook with explanations, fund comparison, portfolio tracking,
> price alerts, curated news with source-reliability labels, and full data-provenance on every screen.

## Ekran görüntüleri
*Görüntüler örnek veriyle alınmıştır.*

| Piyasa | Analiz |
|---|---|
| ![Piyasa](docs/ekran/1-piyasa.png) | ![Analiz](docs/ekran/2-analiz.png) |
| **Teknik görünüm ve gerekçeleri** | **Popüler hisseler** |
| ![Teknik görünüm](docs/ekran/3-teknik-gorunum.png) | ![Popüler](docs/ekran/4-populer.png) |

## Özellikler
| Sekme | Ne yapar |
|---|---|
| 🌍 Piyasa | İzleme listesi; fiyatlar 30 saniyede bir tazelenir |
| ⭐ Popüler | BIST 30 hisseleri ve en çok yatırımcısı olan fonlar; her biri için kısa / uzun vade görünümü, filtreleme |
| 🔎 Analiz | Popüler listeden seçim; dönem: 1 saat, 1 gün, 1 hafta, 1-3-6 ay, 1-2-5 yıl; mum grafik, 20/50/200 günlük ortalama, Bollinger, RSI, MACD; ALINIR / ALINMAZ / NÖTR teknik görünüm ve her kuralın gerekçesi; sinyal karnesi (kuralların son 5 yıldaki tutma oranı, rastgele güne karşı); getiri, oynaklık, en büyük düşüş |
| 🏢 Temel analiz (BIST) | F/K, PD/DD, piyasa değeri, çeyreklik gelir tablosu, analist hedef fiyatı, KAP bildirimleri |
| 💬 Yorumlar ve haberler | Hisse hakkında yazılanlar: ne zaman, nerede yazıldığı ve kaynağın güvenilirlik etiketi (✅ resmî · 🟢 tanınmış · ⚠️ doğrulanmamış) |
| 📊 Fon Karşılaştır | 10 fona kadar getiri, risk, büyüklük ve normalize getiri grafiği |
| 💼 Portföy | Güncel değer, kâr/zarar, dağılım; portföy karnesi: aynı para BIST 100 / dolar / altın / mevduatta olsaydı |
| 🔔 Alarmlar | "Fiyat X'in üstüne çıkarsa / altına inerse"; Windows bildirimi; portföydeki hisseler için yeni KAP bildirimi uyarısı |
| 📡 Veri Kaynakları | Hangi verinin hangi kaynaktan, ne gecikmeyle geldiği |

## Mimari
```
uygulama.pyw → masaüstü başlatıcı (sunucu + Edge uygulama penceresi, kapanınca temizlik)
app.py       → arayüz (sekmeler, önbellek, 30 sn yenileme)
bayat.py     → önbellek (eski veriyi gösterip arka planda tazeleme)
tefas.py     → TEFAS istemcisi
tarama.py    → arka planda fırsat taraması
arama.py     → Türkçe uyumlu hisse arama
tests/       → otomatik testler
veri.py      → veri katmanı: kaynak seçimi, tekrar deneme, yedek kaynak, tazelik kontrolü, kaynak etiketleme
analiz.py    → göstergeler (SMA, RSI-Wilder, MACD, Bollinger) ve kural tabanlı sinyal motoru
```
- **Güvenilirlik:** her istek tekrar denenir; ana kaynak düşerse yedek kaynağa geçilir ve ekranda belirtilir;
  eski/bozuk veri uyarı verir; hatalar `kayitlar/hata.log`'a yazılır.
- **Güvenlik:** sabit sürümlü bağımlılıklar, izole sanal ortam, varsayılan olarak yalnız yerel erişim,
  kullanım istatistiği kapalı, telefon modunda her açılışta değişen erişim kodu (5 hatalı denemede 5 dk kilit),
  sertifikası doğrulanmayan bağlantı kurulmaz, dış kaynaklı bağlantılar yalnızca http/https,
  disk önbelleği JSON (pickle yok), `guvenlik_kontrol.bat` ile pip-audit + Windows Defender taraması.

**Teknolojiler:** Python · pandas · NumPy · Plotly · borsapy · yfinance · Streamlit

## Kurulum ve çalıştırma (Windows)
1. Python 3.11+ kur ("Add python.exe to PATH" işaretli).
2. `kur.bat` → kütüphaneler OneDrive dışına (`%LOCALAPPDATA%\BorsaFonAnaliz`) kurulur, masaüstüne simge eklenir.
3. Masaüstündeki Borsa ve Fon Analiz simgesiyle açılır (Edge uygulama penceresi). Pencere kapanınca sunucu da kapanır. Telefon için: `baslat_telefon.bat`.

## Testler
`pytest` ile 32 otomatik test: gösterge hesapları (RSI, hareketli ortalama), sinyal kuralları, Türkçe hisse arama,
önbellek davranışı, TEFAS istemcisi ve güvenlik kontrolleri. GitHub Actions her yüklemede testleri çalıştırır.

```
pip install -r requirements.txt pytest
pytest -q
```

## Veri kaynakları
TradingView (BIST, ~15 dk gecikmeli) · İş Yatırım (oranlar, finansal tablolar) · KAP (bildirimler) ·
hedeffiyat.com.tr · TEFAS · doviz.com / canlidoviz · BtcTurk · Yahoo Finance (yurt dışı + yedek) · Google Haberler.

> Teknik görünüm göstergelerin basit kurallarla yorumudur; yatırım tavsiyesi değildir.

## Lisans
© 2026 erenholta – **Tüm hakları saklıdır.** Kod yalnızca incelenmek için yayımlanmıştır; izinsiz kullanılamaz,
kopyalanamaz ve dağıtılamaz. Ayrıntı: [LICENSE](LICENSE).
