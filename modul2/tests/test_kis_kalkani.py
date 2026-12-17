import pytest
from risk_motoru import (
    en_yakin_hastane_rota,
    manuel_durum_uygula,
    risk_puani_hesapla,
    tum_yollari_degerlendir,
    yukle_json,
)

ORNEK_TESTLER = yukle_json("ornek_testler.json")
HAVA = yukle_json("hava.json")
YOLLAR = yukle_json("yollar.json")
YERLESIMLER = yukle_json("yerlesimler.json")


def test_risk_ornek_testler():
    yol_ornekleri = [t for t in ORNEK_TESTLER if "yol" in t]
    assert len(yol_ornekleri) >= 3
    for t in yol_ornekleri:
        sonuclar = tum_yollari_degerlendir(YOLLAR, HAVA, t["saat"], {})
        bulunan = next(y for y in sonuclar if y["id"] == t["yol"])
        assert bulunan["skor"] == t["beklenen_skor"], f"{t['yol']} @ {t['saat']} skor uyuşmadı"
        assert bulunan["durum"] == t["beklenen_durum"], f"{t['yol']} @ {t['saat']} durum uyuşmadı"


def test_risk_manuel_kapali_onceligi():
    assert manuel_durum_uygula("acik", "kapali") == "kapali"
    assert manuel_durum_uygula("riskli", "kapali") == "kapali"


def test_risk_manuel_en_az_riskli():
    assert manuel_durum_uygula("acik", "riskli") == "riskli"
    assert manuel_durum_uygula("kapali", "riskli") == "kapali"


def test_rota_ornek_testler():
    rota_ornekleri = [t for t in ORNEK_TESTLER if "sorgu" in t]
    assert len(rota_ornekleri) >= 2
    for t in rota_ornekleri:
        kaynak = t["sorgu"].split()[0]
        sonuc = en_yakin_hastane_rota(kaynak, t["arac"], t["saat"], YERLESIMLER, YOLLAR, HAVA, {})
        assert sonuc["hedef"] == t["beklenen_hedef"]
        assert sonuc["maliyet"] == t["beklenen_maliyet"]
        assert sonuc["yollar"] == t["beklenen_yollar"]


def test_rota_ulasilamaz():
    # K08'e çıkan iki yolu (Y19, Y20) manuel kapatalım
    manuel = {"Y19": "kapali", "Y20": "kapali"}
    sonuc = en_yakin_hastane_rota("K08", "4x4", "07:00", YERLESIMLER, YOLLAR, HAVA, manuel)
    assert sonuc["durum"] == "ULAŞILAMAZ"