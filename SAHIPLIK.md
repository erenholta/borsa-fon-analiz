# Sahiplik, güvenlik ve gizlilik

## Sahiplik
Bu klasördeki kaynak kod (app.py, analiz.py, veri.py ve .bat dosyaları) şirketimiz için yazılmıştır ve
şirketimize aittir. © 2026 erenholta – Tüm hakları saklıdır. GitHub'da herkese açık
görünür olması (CV için) kullanım izni anlamına gelmez; ayrıntı LICENSE dosyasında. Kod tamamen açık ve okunabilir Python'dur; içinde
gizli, şifrelenmiş ya da derlenmiş (exe) parça yoktur.

Kullanılan hazır kütüphaneler açık kaynaklıdır; ticari ve şahsi kullanıma izin veren lisanslara sahiptir
ve bu projenin kodu üzerinde hak iddia etmezler:

| Kütüphane | Sürüm | Lisans | Ne için |
|---|---|---|---|
| streamlit | 1.68.0 | Apache-2.0 | Ekran / arayüz |
| borsapy | 0.6.0 | Apache-2.0 | BIST, TEFAS, döviz, kripto verisi |
| yfinance | 1.8.0 | Apache-2.0 | Yurt dışı veri ve yedek kaynak |
| plotly | 7.2.0 | MIT | Grafikler |
| pandas | 3.0.5 | BSD-3 | Tablo hesapları |
| numpy | 2.5.3 | BSD-3 | Sayısal hesap |

TEFAS fon verisi kendi yazdığımız `tefas.py` ile TEFAS'ın 2026 yeni sistemine doğrudan bağlanır
(adresler açık kaynak borsapy 0.11'den öğrenildi, Apache-2.0).

Not: borsapy henüz "alfa" aşamasında bir kütüphanedir; bu yüzden uygulamada yedek veri kaynağı ve
hata kaydı (kayitlar/hata.log) vardır.

## Virüs ve güvenlik
- Kütüphaneler yalnızca resmî Python deposundan (pypi.org), **sabit sürümlerle** ve sadece hazır paket
  olarak (`--only-binary`) kurulur; kurulum sırasında dışarıdan kod derlenmez.
- Her şey bu klasördeki izole ortama (`.venv`) kurulur; bilgisayarın geri kalanına dokunulmaz.
  Silmek için klasörü silmek yeterlidir.
- `guvenlik_kontrol.bat`: kütüphanelerde bilinen güvenlik açığı taraması (pip-audit) + Windows Defender
  ile klasör taraması yapar. Kurulumdan sonra ve her güncellemeden sonra çalıştır.
- Uygulama varsayılan olarak **sadece bu bilgisayardan** açılır (127.0.0.1). Telefon için
  `baslat_telefon.bat` kullanılır ve sadece güvenilen Wi-Fi'de açılmalıdır.

## Gizlilik – uygulama hangi adreslere bağlanır?
Sadece veri okumak için: TradingView, İş Yatırım, KAP, hedeffiyat.com.tr, TEFAS, doviz.com/canlidoviz,
BtcTurk, Yahoo Finance, Google Haberler. Hiçbirine portföy, alarm ya da kişisel bilgi gönderilmez.
Bildirimler Windows'un kendi bildirim sistemiyle bu bilgisayarda gösterilir; dışarı mesaj gönderilmez.
Portföy ve alarmlar sadece bu bilgisayarda `kayitlar/` klasöründe durur. Kullanım istatistiği kapalıdır.
