import json
import logging
import os
import re
from pathlib import Path
from fastapi import FastAPI, Header, HTTPException, Query
from pydantic import BaseModel

logging.basicConfig(level=logging.INFO, format="%(asctime)s [KIS-KALKANI] %(levelname)s: %(message)s")
logger = logging.getLogger("kis_kalkani")

app = FastAPI(title="Kış Kalkanı — Birleşik Sistem (Modül 1 + 2 + 3)")

BASE_DIR = Path(__file__).parent
DATA_DIR = BASE_DIR / "modul2"  # Mevcut JSON verileri ve risk_motoru buradan okunur
SHARED_API_KEY = os.getenv("SHARED_API_KEY", "kis-kalkani-gizli-anahtar-2026")

# --- Verileri Yükle ---
def _json_yukle(dosya_adi: str, varsayilan):
    yol = DATA_DIR / dosya_adi
    if yol.exists():
        with open(yol, "r", encoding="utf-8") as f:
            return json.load(f)
    return varsayilan

YOLLAR = _json_yukle("yollar.json", [])
YERLESIMLER = _json_yukle("yerlesimler.json", {})
SON_BILINEN_HAVA = _json_yukle("hava.json", [])

# Mevcut risk motorunu içe aktar
import sys
if str(DATA_DIR) not in sys.path:
    sys.path.insert(0, str(DATA_DIR))
import risk_motoru


# ==========================================
# GENEL / SAĞLIK KONTROLÜ
# ==========================================
@app.get("/")
def kok():
    return {
        "proje": "Kış Kalkanı — Bitlis Afet ve Ulaşım Karar Destek Sistemi",
        "moduller": ["Modül 1 (Veri/Harita)", "Modül 2 (Risk ve Rota)", "Modül 3 (Karar Ajanı)"],
        "docs": "/docs",
    }

@app.get("/health")
def health():
    return {"durum": "ok", "servis": "birlesik-sistem"}


# ==========================================
# MODÜL 1 — VERİ UÇLARI
# ==========================================
@app.get("/yollar")
def get_yollar():
    return YOLLAR

@app.get("/yerlesimler")
def get_yerlesimler():
    return YERLESIMLER


# ==========================================
# MODÜL 2 — HAVA, RİSK VE ROTA
# ==========================================
@app.get("/hava")
def get_hava(ilce: str = Query(...), saat: str = Query("10")):
    saat_str = str(saat).zfill(2)
    if hasattr(risk_motoru, "hava_bul"):
        sonuc = risk_motoru.hava_bul(SON_BILINEN_HAVA, ilce, saat_str)
        if sonuc:
            return sonuc
    raise HTTPException(status_code=404, detail="Hava verisi bulunamadı")

@app.get("/risk-ve-rota")
def risk_ve_rota(
    kaynak: str = Query(..., description="Başlangıç yerleşimi"),
    saat: str = Query("10", description="Saat (00-23)"),
    arac_tipi: str = Query("standart", description="standart veya 4x4"),
    hava_bozuk: bool = Query(False),
    x_api_key: str = Header(None),
):
    if x_api_key is not None and x_api_key != SHARED_API_KEY:
        raise HTTPException(status_code=401, detail="Geçersiz X-API-Key")

    hava_durumu = "son bilinen veri kullanıldı (anlık hava alınamadı)" if hava_bozuk else "güncel"
    saat_str = str(saat).zfill(2)

    yol_sonuclari = []
    for yol in YOLLAR:
        ilce = yol.get("ilce", "")
        hava = risk_motoru.hava_bul(SON_BILINEN_HAVA, ilce, saat_str) if hasattr(risk_motoru, "hava_bul") else None
        if hava is None and SON_BILINEN_HAVA:
            hava = SON_BILINEN_HAVA[0]
        if hava is None:
            hava = {"kar_cm": 0, "ruzgar_kmh": 0, "sicaklik_c": 0}

        if hasattr(risk_motoru, "risk_puani_hesapla"):
            skor, durum = risk_motoru.risk_puani_hesapla(yol, hava)
        else:
            skor, durum = 0, "acik"

        yol_sonuclari.append({
            "id": yol.get("id"),
            "skor": skor,
            "durum": durum,
            "gerekce": f"{yol.get('id')} {durum} (skor {skor}, kar {hava.get('kar_cm', 0)} cm, rüzgâr {hava.get('ruzgar_kmh', 0)} km/s)",
        })

    if hasattr(risk_motoru, "en_iyi_rota"):
        rota_sonuc = risk_motoru.en_iyi_rota(kaynak, arac_tipi, saat_str, YOLLAR, YERLESIMLER, SON_BILINEN_HAVA)
    else:
        kullanilabilir = [y for y in yol_sonuclari if y["durum"] != "kapali"]
        rota_sonuc = {
            "hastane": "Bitlis Devlet Hastanesi",
            "maliyet": sum(y["skor"] + 1 for y in kullanilabilir[:2]),
            "rota": [y["id"] for y in kullanilabilir[:2]],
        }

    return {
        "kaynak": kaynak,
        "saat": f"{saat_str}:00",
        "arac_tipi": arac_tipi,
        "hava_verisi": hava_durumu,
        "rota_sonuc": rota_sonuc,
        "yol_detaylari": yol_sonuclari,
    }


# ==========================================
# MODÜL 3 — DOĞAL DİL KARAR AJANI
# ==========================================
class SoruIstegi(BaseModel):
    soru: str
    hava_bozuk: bool = False

@app.post("/sor")
def sor(istek: SoruIstegi):
    logger.info(f"ADIM 1 - Soru çözümleniyor: {istek.soru}")
    saat_eslesme = re.search(r"(\d{1,2}):\d{2}", istek.soru)
    saat = saat_eslesme.group(1).zfill(2) if saat_eslesme else "10"
    arac_tipi = "4x4" if "4x4" in istek.soru.lower() or "arazi" in istek.soru.lower() else "standart"
    kaynak_eslesme = re.search(r"([A-ZÇĞİÖŞÜ][a-zçğıöşü]+)(?:'tan|'ten|'dan|'den|’tan|’ten|’dan|’den)", istek.soru)
    kaynak = kaynak_eslesme.group(1) if kaynak_eslesme else "Taşlıyamaç"

    logger.info(f"ADIM 2 - Motor çağrılıyor: kaynak={kaynak}, saat={saat}, arac={arac_tipi}")
    veri = risk_ve_rota(kaynak=kaynak, saat=saat, arac_tipi=arac_tipi, hava_bozuk=istek.hava_bozuk, x_api_key=SHARED_API_KEY)

    rota_bilgi = veri["rota_sonuc"]
    hastane = rota_bilgi.get("hastane", "Bilinmiyor")
    maliyet = rota_bilgi.get("maliyet", "ULAŞILAMAZ")
    rota_listesi = rota_bilgi.get("rota", [])

    cevap = (
        f"{kaynak} çıkışlı {saat}:00 ({arac_tipi}) seferi için güvenli rota bulunamadı: ULAŞILAMAZ."
        if maliyet == "ULAŞILAMAZ" or not rota_listesi
        else f"{hastane}, {maliyet} birim maliyetle ulaşılır."
    )
    gerekceler = [y["gerekce"] for y in veri["yol_detaylari"] if y["id"] in rota_listesi or y["durum"] == "kapali"]
    if veri["hava_verisi"] != "güncel":
        gerekceler.append(f"Uyarı: {veri['hava_verisi']}.")

    return {
        "soru": istek.soru,
        "cevap": cevap,
        "rota": rota_listesi,
        "gerekce": gerekceler,
        "hava_verisi": veri["hava_verisi"],
    }