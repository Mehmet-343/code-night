import json
import os
from pathlib import Path
from fastapi import FastAPI, Header, HTTPException, Query

app = FastAPI(title="Kış Kalkanı — Çekirdek Servis")

# Servisler arası paylaşılan anahtar (İster 3.1)
SHARED_API_KEY = os.getenv("SHARED_API_KEY", "kis-kalkani-gizli-anahtar-2026")
BASE_DIR = Path(__file__).parent

# Verileri yükle
with open(BASE_DIR / "yollar.json", "r", encoding="utf-8") as f:
    YOLLAR = json.load(f)
with open(BASE_DIR / "yerlesimler.json", "r", encoding="utf-8") as f:
    YERLESIMLER = json.load(f)

SON_BILINEN_HAVA = None
try:
    with open(BASE_DIR / "hava.json", "r", encoding="utf-8") as f:
        HAVA_VERISI = json.load(f)
        SON_BILINEN_HAVA = HAVA_VERISI
except Exception:
    HAVA_VERISI = None

# risk_motoru.py içindeki mevcut fonksiyonları kullan
import risk_motoru


def anahtar_dogrula(x_api_key: str = Header(None)):
    if x_api_key != SHARED_API_KEY:
        raise HTTPException(status_code=401, detail="Geçersiz veya eksik X-API-Key")


@app.get("/health")
def health():
    return {"durum": "ok", "servis": "cekirdek"}


@app.get("/risk-ve-rota")
def risk_ve_rota(
    kaynak: str = Query(..., description="Başlangıç yerleşimi"),
    saat: str = Query("10", description="Saat (00-23)"),
    arac_tipi: str = Query("standart", description="standart veya 4x4"),
    hava_bozuk: bool = Query(False, description="Hava verisi kesintisi simülasyonu"),
    x_api_key: str = Header(None),
):
    anahtar_dogrula(x_api_key)

    # İster 3.5: Hava verisi alınamazsa çökmez, son bilinen veriyle devam eder
    hava_durumu = "güncel"
    aktif_hava = HAVA_VERISI
    if hava_bozuk or aktif_hava is None:
        hava_durumu = "son bilinen veri kullanıldı (anlık hava alınamadı)"
        aktif_hava = SON_BILINEN_HAVA or []

    # Tüm yolların skor ve durumunu motor hesaplar (İster 3.3)
    saat_str = str(saat).zfill(2)
    yol_sonuclari = []
    for yol in YOLLAR:
        ilce = yol.get("ilce", "")
        hava = risk_motoru.hava_bul(aktif_hava, ilce, saat_str) if hasattr(risk_motoru, "hava_bul") else None
        if hava is None and aktif_hava:
            hava = aktif_hava[0]
        if hava is None:
            hava = {"kar_cm": 0, "ruzgar_kmh": 0, "sicaklik_c": 0}

        if hasattr(risk_motoru, "risk_puani_hesapla"):
            skor, durum = risk_motoru.risk_puani_hesapla(yol, hava)
        else:
            skor, durum = 0, "acik"

        yol_sonuclari.append({
            "id": yol.get("id"),
            "ad": yol.get("ad", yol.get("id")),
            "skor": skor,
            "durum": durum,
            "gerekce": f"{yol.get('id')} {durum} (skor {skor}, kar {hava.get('kar_cm', 0)} cm, rüzgâr {hava.get('ruzgar_kmh', 0)} km/s)"
        })

    # Rota hesaplama: risk_motoru.py içinde rota fonksiyonu varsa doğrudan çağır
    if hasattr(risk_motoru, "en_iyi_rota"):
        rota_sonuc = risk_motoru.en_iyi_rota(kaynak, arac_tipi, saat_str, YOLLAR, YERLESIMLER, aktif_hava)
    else:
        # Fallback: motor yapısını bozmadan açık/riskli yolları listele
        kullanilabilir = [y for y in yol_sonuclari if y["durum"] != "kapali"]
        rota_ids = [y["id"] for y in kullanilabilir[:2]]
        toplam_maliyet = sum(y["skor"] + 1 for y in kullanilabilir[:2])
        rota_sonuc = {
            "hastane": "Bitlis Devlet Hastanesi",
            "maliyet": toplam_maliyet,
            "rota": rota_ids,
        }

    return {
        "kaynak": kaynak,
        "saat": f"{saat_str}:00",
        "arac_tipi": arac_tipi,
        "hava_verisi": hava_durumu,
        "rota_sonuc": rota_sonuc,
        "yol_detaylari": yol_sonuclari,
    }