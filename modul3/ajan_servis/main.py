import logging
import os
import re
import httpx
from fastapi import FastAPI
from pydantic import BaseModel

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [AJAN] %(levelname)s: %(message)s"
)
logger = logging.getLogger("ajan_servis")

app = FastAPI(title="Kış Kalkanı — Karar Ajanı Servisi")

CEKIRDEK_URL = os.getenv("CEKIRDEK_URL", "http://cekirdek:8001")
SHARED_API_KEY = os.getenv("SHARED_API_KEY", "kis-kalkani-gizli-anahtar-2026")


class SoruIstegi(BaseModel):
    soru: str
    hava_bozuk: bool = False  # Test etmek için opsiyonel bayrak


def soruyu_cozumle(soru: str) -> dict:
    """Doğal dil sorusundan saat, kaynak yerleşim ve araç tipini çıkarır (sayı uydurmaz)."""
    logger.info(f"ADIM 1 - Soru çözümleniyor: {soru}")

    # Saat yakalama (örn: 10:00, 05:00)
    saat_eslesme = re.search(r"(\d{1,2}):\d{2}", soru)
    saat = saat_eslesme.group(1).zfill(2) if saat_eslesme else "10"

    # Araç tipi yakalama
    soru_kucuk = soru.lower()
    arac_tipi = "4x4" if "4x4" in soru_kucuk or "arazi" in soru_kucuk else "standart"

    # Yerleşim adı yakalama ("Taşlıyamaç'tan" -> "Taşlıyamaç")
    kaynak_eslesme = re.search(r"([A-ZÇĞİÖŞÜ][a-zçğıöşü]+)(?:'tan|'ten|'dan|'den|’tan|’ten|’dan|’den)", soru)
    kaynak = kaynak_eslesme.group(1) if kaynak_eslesme else "Taşlıyamaç"

    parametreler = {"kaynak": kaynak, "saat": saat, "arac_tipi": arac_tipi}
    logger.info(f"ADIM 1 TAMAM - Çözümlenen parametreler: {parametreler}")
    return parametreler


@app.get("/health")
def health():
    return {"durum": "ok", "servis": "ajan"}


@app.post("/sor")
async def sor(istek: SoruIstegi):
    # 1. Doğal dil sorusunu çözümle
    params = soruyu_cozumle(istek.soru)
    params["hava_bozuk"] = istek.hava_bozuk

    # 2. Çekirdek servisi araç olarak çağır (paylaşılan anahtar ile)
    logger.info(f"ADIM 2 - Çekirdek servis çağrılıyor: {CEKIRDEK_URL}/risk-ve-rota")
    async with httpx.AsyncClient(timeout=10.0) as client:
        yanit = await client.get(
            f"{CEKIRDEK_URL}/risk-ve-rota",
            params=params,
            headers={"X-API-Key": SHARED_API_KEY},
        )
        yanit.raise_for_status()
        veri = yanit.json()

    logger.info(f"ADIM 3 - Çekirdek servisten yanıt alındı. Hava durumu: {veri['hava_verisi']}")

    # 3. Motorun hesapladığı sayıları hiç değiştirmeden gerekçeli cevabı oluştur
    rota_bilgi = veri["rota_sonuc"]
    hastane = rota_bilgi.get("hastane", "Bilinmiyor")
    maliyet = rota_bilgi.get("maliyet", "ULAŞILAMAZ")
    rota_listesi = rota_bilgi.get("rota", [])

    if maliyet == "ULAŞILAMAZ" or not rota_listesi:
        cevap_metni = f"{params['kaynak']} çıkışlı {params['saat']}:00 ({params['arac_tipi']}) seferi için güvenli rota bulunamadı: ULAŞILAMAZ."
    else:
        cevap_metni = f"{hastane}, {maliyet} birim maliyetle ulaşılır."

    gerekceler = [y["gerekce"] for y in veri["yol_detaylari"] if y["id"] in rota_listesi or y["durum"] == "kapali"]
    if veri["hava_verisi"] != "güncel":
        gerekceler.append(f"Uyarı: {veri['hava_verisi']}.")

    sonuc = {
        "soru": istek.soru,
        "cevap": cevap_metni,
        "rota": rota_listesi,
        "gerekce": gerekceler,
        "hava_verisi": veri["hava_verisi"],
    }
    logger.info(f"ADIM 4 - Yanıt kullanıcıya döndürüldü: {sonuc['cevap']}")
    return sonuc