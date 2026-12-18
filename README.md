# Kış Kalkanı — Bitlis Yol ve Acil Erişim Karar Destek Sistemi

Bitlis'in ilçe merkezleri, köyleri ve yol ağını kalıcı SQLite veritabanında yöneten; saatlik hava koşullarına göre yol risk skorlarını hesaplayan, en uygun ambulans rotasını çıkaran ve doğal dilde gelen operasyonel sorulara gerekçeli yanıt veren karar destek sistemidir.

---

## Proje Mimarisi

Proje, tüm modüller tek çatı altında olacak şekilde yapılandırılmıştır. Modül 3 kapsamındaki mikroservisler `cekirdek/` ve `ajan/` klasörlerinde ayrılmıştır.

```text
code-night/
├── main.py                # Ana uygulama (Modül 1 + Modül 2 uçları)
├── db.py                  # SQLite veritabanı yönetimi
├── kis_kalkani.db         # Kalıcı veritabanı dosyası
├── risk_motoru.py         # Saatlik risk skoru ve rota hesaplama motoru
├── yollar.json            # Yol ağı veri seti
├── yerlesimler.json       # İlçe merkezleri ve köy veri seti
├── hava.json              # Saatlik hava durumu verileri
├── ornek_testler.json     # Örnek test senaryoları
├── static/                # Harita ve web arayüzü dosyaları
├── tests/                 # Birim testleri (pytest)
├── cekirdek/              # Modül 3 — Çekirdek Servis (port 8001)
├── ajan/                  # Modül 3 — Karar Ajanı Servisi (port 8002)
├── docker-compose.yml     # Modül 3 mikroservis orkestrasyonu
├── requirements.txt       # Python bağımlılıkları
└── .github/workflows/     # GitHub Actions CI yapılandırması
