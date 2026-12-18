# Kış Kalkanı — Bitlis Afet ve Ulaşım Karar Destek Sistemi

Bu repo (`code-night`), Kış Kalkanı kapsamındaki tüm modülleri tek bir proje altında barındırır. Canlı Render servisleri ve GitHub Actions CI yapısının bozulmaması için modüller ilk aşamada oluşturulan klasör yapısında korunmuştur.

## Canlı Demo Linkleri
* **Modül 2 (Risk & Rota API):** https://code-night-modul2.onrender.com/
* **Modül 3 — Çekirdek Servis:** https://code-night-modul3-cekirdek.onrender.com/health
* **Modül 3 — Ajan Servisi (Swagger):** https://code-night-modul3-ajan.onrender.com/docs

## İsterler ve Dosya / Uç Nokta Eşleştirme Tablosu

| İster | Açıklama | Dosya / Uç Nokta | Durum |
| :--- | :--- | :--- | :---: |
| **1.1 – 1.x** | Veri yükleme, temel API ve harita arayüzü | `modul1/` | Tamamlandı |
| **2.1** | `hava.json` verisinin uç noktadan sunulması | `modul2/main.py` (`GET /hava?ilce=...&saat=...`) | Tamamlandı |
| **2.2** | Risk motoru (saatlik skor, durum ve manuel kurallar) | `modul2/risk_motoru.py` | Tamamlandı |
| **2.3** | Rota algoritması (araç tipi, saat, en yakın hastane, `ULAŞILAMAZ`) | `modul2/risk_motoru.py` & `modul2/main.py` | Tamamlandı |
| **2.4** | Haritada saat seçiciye göre yolların yeniden renklenmesi | `modul2/` | Tamamlandı |
| **2.5** | Risk ve rota fonksiyonları için birim testler | `modul2/` (`pytest`) | Tamamlandı |
| **2.6** | Git akışı (`main`, `dev`, `feature/*`, PR ile birleştirme) | Repo genelinde (`main`, `dev`, `feature/modul2-risk-rota`, `feature/modul3-ajan-servisler`) | Tamamlandı |
| **2.7** | CI: Her push'ta otomatik testlerin çalışması | `.github/workflows/ci.yml` (`python -m pytest`) | Tamamlandı |
| **3.1** | İki ayrı servis (çekirdek + ajan) ve `X-API-Key` doğrulaması | `modul3/cekirdek_servis/main.py` & `modul3/ajan_servis/main.py` | Tamamlandı |
| **3.2** | Doğal dil soru çözümleme, araç çağrısı ve gerekçeli JSON yanıt | `modul3/ajan_servis/main.py` (`POST /sor`) | Tamamlandı |
| **3.3** | Sayıların yapay zeka tarafından uydurulmaması (motor hesaplaması) | `modul3/cekirdek_servis/main.py` (`GET /risk-ve-rota`) | Tamamlandı |
| **3.4** | `docker compose up`, `/health` uçları ve adım loglama | `modul3/docker-compose.yml`, `GET /health` (her iki serviste) | Tamamlandı |
| **3.5** | Hava verisi kesintisinde son bilinen veriyle çökmeden yanıt verme | `modul3/cekirdek_servis/main.py` (`hava_bozuk` / `SON_BILINEN_HAVA`) | Tamamlandı |
