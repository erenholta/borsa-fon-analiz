# Borsa & Fon Analiz (şahsi kullanım)

Alım-satım yapmaz; veriyi, göstergeleri ve kural tabanlı teknik görünümü (ALINIR / ALINMAZ / NÖTR) gösterir.

## Kurulum (bir kez)
1. https://www.python.org/downloads/ adresinden Python 3.11 veya üstünü kur. Kurulumda **"Add python.exe to PATH"** kutusunu işaretle.
2. **`kur.bat`** dosyasına çift tıkla. Kütüphaneler OneDrive **dışına** (`%LOCALAPPDATA%\BorsaFonAnaliz`) kurulur,
   indirme önbelleği silinir, masaüstüne ve Başlat menüsüne **"Borsa ve Fon Analiz"** simgesi eklenir.
3. Bundan sonra uygulamayı masaüstündeki simgeden aç. Kendi penceresinde açılır; pencereyi kapatınca tamamen kapanır.

Kaldırmak için `kaldir.bat` (kodun ve kayıtların silinmez). `baslat.bat` hata ayıklama içindir (siyah pencerede çalışır).

## Telefondan kullanma
`baslat_telefon.bat` ile başlat; telefon aynı Wi-Fi'deyken `http://BILGISAYAR-IP:8501` adresini aç
(IP'yi bilgisayarda `ipconfig` komutundaki "IPv4 Address" satırından öğren).
Tarayıcı menüsünden "Ana ekrana ekle" dersen uygulama gibi açılır.
Windows ilk açılışta güvenlik duvarı izni sorarsa "Özel ağlar"a izin ver.

## Güvenlik ve sahiplik
Ayrıntılar `SAHIPLIK.md` dosyasında. Kurulumdan sonra bir kez `guvenlik_kontrol.bat` çalıştır
(kütüphane açık taraması + Windows Defender taraması). Fiyatlar 30 saniyede bir tazelenir.

## Sekmeler
- **Piyasa**: İzleme listesi, 30 saniyede bir yenilenir.
- **Analiz**: Grafik (mum, 20/50/200 ortalama, Bollinger), RSI, MACD, teknik görünüm ve nedenleri, getiri ve risk; BIST için F/K, PD/DD, gelir tablosu, haberler.
- **Fon Karşılaştır**: TEFAS fonlarını getiri, risk, büyüklük ve grafikle yan yana koyar.
- **Portföy**: Elindekileri gir; güncel değer, kâr/zarar ve dağılım.
- **Alarmlar**: "THYAO 300'ün üstüne çıkarsa" gibi koşullar; uygulama açıkken kontrol edilir.

Kayıtlar `kayitlar/` klasöründe CSV olarak durur.

## Veri
- BIST, TEFAS, döviz/altın, kripto (BtcTurk): borsapy kütüphanesi. BIST ücretsiz veride yaklaşık 15 dk gecikmelidir; fonlar günlük fiyatlanır.
- Yurt dışı hisse/kripto: Yahoo Finance (yfinance). Kodlar: AAPL, NVDA, BTC-USD, ^GSPC…

## Teknik görünüm kuralları
Her kural +1 / −1 / 0 puan verir; toplam +2 ve üstü ALINIR, −2 ve altı ALINMAZ, arası NÖTR:
fiyat–50 günlük ortalama, 50–200 günlük ortalama, RSI (30/70), MACD–sinyal çizgisi, Bollinger bantları.
Göstergelerin yorumudur, kesinlik ve tavsiye değildir.
