import json
import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).parent / "kis_kalkani.db"
BASE_DIR = Path(__file__).parent


def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_conn()
    cur = conn.cursor()

    cur.execute("""
    CREATE TABLE IF NOT EXISTS yerlesimler (
        id TEXT PRIMARY KEY,
        ad TEXT NOT NULL,
        ilce TEXT NOT NULL,
        tur TEXT NOT NULL,
        rakim_m REAL NOT NULL,
        lat REAL NOT NULL,
        lon REAL NOT NULL,
        hastane INTEGER DEFAULT 0,
        nufus INTEGER DEFAULT 0
    )
    """)

    cur.execute("""
    CREATE TABLE IF NOT EXISTS yollar (
        id TEXT PRIMARY KEY,
        baslangic TEXT NOT NULL,
        bitis TEXT NOT NULL,
        uzunluk_km REAL NOT NULL,
        tip TEXT NOT NULL,
        en_yuksek_rakim_m REAL NOT NULL,
        hava_bolgesi TEXT NOT NULL,
        durum TEXT NOT NULL,
        FOREIGN KEY (baslangic) REFERENCES yerlesimler(id),
        FOREIGN KEY (bitis) REFERENCES yerlesimler(id)
    )
    """)

    cur.execute("""
    CREATE TABLE IF NOT EXISTS yol_gecmisi (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        yol_id TEXT NOT NULL,
        kim TEXT NOT NULL,
        ne_zaman TEXT NOT NULL,
        eski_durum TEXT NOT NULL,
        yeni_durum TEXT NOT NULL,
        gerekce TEXT NOT NULL,
        FOREIGN KEY (yol_id) REFERENCES yollar(id)
    )
    """)

    conn.commit()
    import_json_if_empty(conn)
    conn.close()


def import_json_if_empty(conn):
    cur = conn.cursor()
    count_y = cur.execute("SELECT COUNT(*) FROM yerlesimler").fetchone()[0]
    y_file = BASE_DIR / "yerlesimler.json"
    if count_y == 0 and y_file.exists():
        data = json.loads(y_file.read_text(encoding="utf-8"))
        for m in data.get("merkezler", []):
            cur.execute("""
                INSERT INTO yerlesimler (id, ad, ilce, tur, rakim_m, lat, lon, hastane, nufus)
                VALUES (?, ?, ?, 'merkez', ?, ?, ?, ?, ?)
            """, (
                m["id"], m["ad"], m["ilce"], m["rakim_m"], m["lat"], m["lon"],
                1 if m.get("hastane", True) else 0, m.get("nufus", 0)
            ))
        for k in data.get("koyler", []):
            cur.execute("""
                INSERT INTO yerlesimler (id, ad, ilce, tur, rakim_m, lat, lon, hastane, nufus)
                VALUES (?, ?, ?, 'koy', ?, ?, ?, ?, ?)
            """, (
                k["id"], k["ad"], k["ilce"], k["rakim_m"], k["lat"], k["lon"],
                1 if k.get("hastane", False) else 0, k.get("nufus", 0)
            ))

    count_r = cur.execute("SELECT COUNT(*) FROM yollar").fetchone()[0]
    r_file = BASE_DIR / "yollar.json"
    if count_r == 0 and r_file.exists():
        data = json.loads(r_file.read_text(encoding="utf-8"))
        yol_listesi = data if isinstance(data, list) else data.get("yollar", [])
        for y in yol_listesi:
            cur.execute("""
                INSERT INTO yollar (id, baslangic, bitis, uzunluk_km, tip, en_yuksek_rakim_m, hava_bolgesi, durum)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                y["id"], y["baslangic"], y["bitis"], y["uzunluk_km"], y["tip"],
                y["en_yuksek_rakim_m"], y["hava_bolgesi"], y["durum"]
            ))
    conn.commit()