# ⚡ SEO Bot Pro

Google arama sonuçlarında hedef sitenizin CTR ve sıralama performansını artıran bot. Modern dark-mode GUI ile kolay kullanım.

## Gereksinimler

- Python 3.10+
- Windows / macOS / Linux

## Kurulum & Çalıştırma

### Windows

`SEO Bot Pro.bat` dosyasına çift tıklayın. İlk açılışta sanal ortam ve bağımlılıklar otomatik yüklenir.

### macOS / Linux

```bash path=null start=null
chmod +x launch.sh
./launch.sh
```

### Manuel Kurulum

```bash path=null start=null
pip install -r requirements.txt
python seo_bot_gui.py
```

## Kullanım

### 1. Anahtar Kelimeler

Sol paneldeki metin kutusuna anahtar kelimeleri yazın. **Her satır ayrı bir keyword** olarak çalışır.

```text path=null start=null
python öğren
python dersleri
python kursu
```

### 2. Hedef Domain

Arama sonuçlarında tıklanmasını istediğiniz sitenin domain'ini girin.

```text path=null start=null
orneksite.com
```

### 3. Tekrar Sayısı

Slider ile her keyword için kaç tur çalışacağını ayarlayın (1-50).

### 4. 2captcha API Key

Google CAPTCHA çıkarsa otomatik çözmek için [2captcha.com](https://2captcha.com) API anahtarınızı girin. Opsiyoneldir — CAPTCHA gelmezse gerekmez.

### 5. Proxy Ayarları

- **📂 Proxy Aç** — `proxies.txt` dosyasını düzenlemek için açar
- **🔄 Yenile** — proxy sayısını günceller
- **🧪 Test** — tüm proxy'leri test eder, çalışanları/bozukları gösterir

`proxies.txt` içine her satıra bir proxy yazın:

```text path=null start=null
ip:port
ip:port:kullanici:sifre
kullanici:sifre@ip:port
http://kullanici:sifre@ip:port
socks5://kullanici:sifre@ip:port
```

### 6. Gelişmiş Ayarlar

- **Max Google Sayfa** — hedef kaçıncı sayfaya kadar aranacak (varsayılan: 5)
- **Min/Max Kalma (sn)** — sitede kalma süresi aralığı (varsayılan: 30-90 sn)
- **Tekrar Aralığı (dk)** — zamanlayıcı; bot bitince belirtilen süre sonra otomatik tekrar başlar. 0 = kapalı.

### 7. Başlat / Durdur

- **▶ BAŞLAT** — botu çalıştırır
- **⏹ DURDUR** — botu anında durdurur

### 8. İstatistik Paneli

Log alanının üstünde canlı istatistikler gösterilir:

- **Toplam Tur** — çalıştırılan toplam tur sayısı
- **Başarılı** — hedef domain bulunan ve tıklanan turlar
- **Başarısız** — hedef bulunamayan turlar
- **Ort. Sıra** — ortalama Google sıralaması

### 9. Geçmiş

**📊 Geçmiş** butonuna tıklayarak tüm geçmiş sonuçları görüntüleyin. Veriler `history.json` dosyasında saklanır.

### 10. Loglar

- Canlı log ekranında tüm işlemler renkli olarak gösterilir
- Loglar otomatik olarak `logs/` klasörüne tarih bazlı kaydedilir (örn: `logs/2026-02-18.log`)

## Dosya Yapısı

```
├── SEO Bot Pro.bat      # Windows launcher
├── launch.sh            # macOS/Linux launcher
├── launch.py            # Cross-platform launcher
├── seo_bot_gui.py       # GUI arayüzü
├── seo_bot_fast.py      # Bot motoru
├── requirements.txt     # Python bağımlılıkları
├── proxies.txt          # Proxy listesi (elle oluşturulur)
├── seo_settings.json    # Kaydedilmiş ayarlar (otomatik)
├── history.json         # Sonuç geçmişi (otomatik)
└── logs/                # Log dosyaları (otomatik)
```
