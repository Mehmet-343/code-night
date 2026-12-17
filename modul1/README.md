# Kış Kalkanı — Bitlis Yol ve Acil Erişim Karar Destek Sistemi

Bitlis'in ilçe merkezleri, köyleri ve yol ağını kalıcı SQLite veritabanında tutan; harita üzerinde yol durumlarını (yeşil/turuncu/kırmızı) gösteren ve yetkili güncellemelerini geçmişe kaydeden karar destek sistemidir.

## Kurulum ve Çalıştırma
```bash
python -m pip install -r requirements.txt
python -m uvicorn main:app --reload --port 8000