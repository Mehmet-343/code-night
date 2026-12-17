import heapq
import json
from pathlib import Path

BASE_DIR = Path(__file__).parent

YOL_TIPI_PUAN = {"asfalt": 0, "stabilize": 1, "toprak": 2}


def yukle_json(dosya_adi: str):
    with open(BASE_DIR / dosya_adi, encoding="utf-8") as f:
        return json.load(f)


def saat_kodu(saat) -> str:
    """'05', 5, '05:00' veya '2027-01-15T05:00' gibi girdileri '05' formatına çevirir."""
    s = str(saat).strip()
    if "T" in s:
        s = s.split("T")[1]
    if ":" in s:
        s = s.split(":")[0]
    return s.zfill(2)


def hava_bul(hava_verisi: list, ilce: str, saat) -> dict | None:
    hedef_saat = saat_kodu(saat)
    for h in hava_verisi:
        if h["ilce"] == ilce and h["zaman"].endswith(f"T{hedef_saat}:00"):
            return h
    return None


def risk_puani_hesapla(yol: dict, hava: dict) -> tuple[int, str]:
    """Saf risk skoru ve ham durum hesaplar (manuel durum hariç)."""
    puan = 0

    # 1. Yol tipi
    puan += YOL_TIPI_PUAN.get(yol.get("tip", "asfalt"), 0)

    # 2. Kar
    kar = hava.get("kar_cm", 0)
    if kar >= 50:
        puan += 3
    elif kar >= 30:
        puan += 2
    elif kar >= 10:
        puan += 1

    # 3. Rüzgâr
    ruzgar = hava.get("ruzgar_kmh", 0)
    if ruzgar >= 60:
        puan += 2
    elif ruzgar >= 40:
        puan += 1

    # 4. Rakım (yolun en yüksek noktası >= 1800 m)
    rakim = yol.get("en_yuksek_rakim_m", yol.get("max_rakim_m", yol.get("rakim_m", 0)))
    if rakim >= 1800:
        puan += 1

    # 5. Buzlanma (sıcaklık <= -10 °C)
    if hava.get("sicaklik_c", 0) <= -10:
        puan += 1

    if puan <= 2:
        durum = "acik"
    elif puan <= 4:
        durum = "riskli"
    else:
        durum = "kapali"

    return puan, durum


def manuel_durum_uygula(hesaplanan_durum: str, manuel_durum: str | None) -> str:
    """Yetkili manuel durum kurallarını uygular."""
    if manuel_durum == "kapali":
        return "kapali"
    if manuel_durum == "riskli" and hesaplanan_durum == "acik":
        return "riskli"
    return hesaplanan_durum


def tum_yollari_degerlendir(
    yollar: list, hava_verisi: list, saat, manuel_durumlar: dict | None = None
) -> list[dict]:
    """Verilen saat için tüm yolların risk skoru ve etkin durumunu döndürür."""
    manuel_durumlar = manuel_durumlar or {}
    sonuclar = []

    for y in yollar:
        bolge = y.get("hava_bolgesi")
        hava = hava_bul(hava_verisi, bolge, saat) if bolge else None
        if hava:
            skor, ham_durum = risk_puani_hesapla(y, hava)
        else:
            skor, ham_durum = 0, y.get("durum", "acik")

        manuel = manuel_durumlar.get(y["id"], y.get("durum"))
        etkin_durum = manuel_durum_uygula(ham_durum, manuel)

        sonuclar.append(
            {
                **y,
                "skor": skor,
                "ham_durum": ham_durum,
                "durum": etkin_durum,
                "hava": hava,
            }
        )
    return sonuclar


def en_yakin_hastane_rota(
    kaynak: str,
    arac: str,
    saat,
    yerlesimler: dict,
    yollar: list,
    hava_verisi: list,
    manuel_durumlar: dict | None = None,
) -> dict:
    """Dijkstra ile en düşük maliyetli hastane rotasını bulur."""
    degerlendirilen = tum_yollari_degerlendir(yollar, hava_verisi, saat, manuel_durumlar)

    hastaneler = {m["id"] for m in yerlesimler.get("merkezler", []) if m.get("hastane")}
    if kaynak in hastaneler:
        return {"durum": "OK", "hedef": kaynak, "maliyet": 0, "yollar": []}

    # Komşuluk listesi: dugum -> [(komsu, yol_id, maliyet)]
    adj: dict[str, list[tuple[str, str, float]]] = {}
    for y in degerlendirilen:
        durum = y["durum"]
        if arac == "standart" and durum != "acik":
            continue
        if arac == "4x4" and durum == "kapali":
            continue

        uzunluk = float(y.get("uzunluk_km", 0))
        maliyet = uzunluk * 1.5 if durum == "riskli" else uzunluk

        u, v = y["baslangic"], y["bitis"]
        adj.setdefault(u, []).append((v, y["id"], maliyet))
        adj.setdefault(v, []).append((u, y["id"], maliyet))

    # Dijkstra
    pq: list[tuple[float, str, list[str]]] = [(0.0, kaynak, [])]
    en_iyi: dict[str, float] = {kaynak: 0.0}

    while pq:
        maliyet, dugum, yol_listesi = heapq.heappop(pq)
        if dugum in hastaneler:
            return {
                "durum": "OK",
                "hedef": dugum,
                "maliyet": int(maliyet) if maliyet.is_integer() else round(maliyet, 2),
                "yollar": yol_listesi,
            }
        if maliyet > en_iyi.get(dugum, float("inf")):
            continue

        for komsu, yol_id, adim_maliyet in adj.get(dugum, []):
            yeni_maliyet = maliyet + adim_maliyet
            if yeni_maliyet < en_iyi.get(komsu, float("inf")):
                en_iyi[komsu] = yeni_maliyet
                heapq.heappush(pq, (yeni_maliyet, komsu, yol_listesi + [yol_id]))

    return {"durum": "ULAŞILAMAZ", "hedef": None, "maliyet": None, "yollar": []}