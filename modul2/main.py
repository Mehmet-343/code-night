from datetime import datetime, timezone , timedelta
from pathlib import Path
from typing import Optional
from db import get_conn, init_db
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from risk_motoru import (
    en_yakin_hastane_rota,
    hava_bul,
    tum_yollari_degerlendir,
    yukle_json,
)
tr_saati = timezone(timedelta(hours=3))
ne_zaman = datetime.now(tr_saati).strftime("%Y-%m-%d %H:%M:%S")
app = FastAPI(title="Kış Kalkanı API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

GECERLI_DURUMLAR = {"acik", "riskli", "kapali"}


class DurumGuncelle(BaseModel):
    durum: str
    kim: str
    gerekce: str


@app.on_event("startup")
def on_startup():
    init_db()


@app.get("/api/yerlesimler")
def list_yerlesimler(
    ilce: Optional[str] = Query(None),
    sirala: Optional[str] = Query(None, description="rakim_m veya nufus"),
    yon: str = Query("asc", description="asc veya desc"),
):
    conn = get_conn()
    sql = "SELECT * FROM yerlesimler WHERE 1=1"
    params = []

    if ilce:
        sql += " AND LOWER(ilce) = LOWER(?)"
        params.append(ilce)

    sira_map = {"rakim_m": "rakim_m", "rakim": "rakim_m", "nufus": "nufus"}
    if sirala in sira_map:
        order_dir = "DESC" if yon.lower() == "desc" else "ASC"
        sql += f" ORDER BY {sira_map[sirala]} {order_dir}"

    rows = conn.execute(sql, params).fetchall()
    conn.close()
    return [dict(r) for r in rows]


@app.get("/api/yerlesimler/{yerlesim_id}")
def get_yerlesim_detay(yerlesim_id: str):
    conn = get_conn()
    y = conn.execute(
        "SELECT * FROM yerlesimler WHERE id = ?", (yerlesim_id,)
    ).fetchone()
    if not y:
        conn.close()
        raise HTTPException(status_code=404, detail="Yerleşim bulunamadı.")

    yollar = conn.execute(
        "SELECT * FROM yollar WHERE baslangic = ? OR bitis = ?",
        (yerlesim_id, yerlesim_id),
    ).fetchall()

    komsu_ids = set()
    for r in yollar:
        if r["baslangic"] != yerlesim_id:
            komsu_ids.add(r["baslangic"])
        if r["bitis"] != yerlesim_id:
            komsu_ids.add(r["bitis"])

    komsular = []
    if komsu_ids:
        placeholders = ",".join(["?"] * len(komsu_ids))
        komsular = [
            dict(row)
            for row in conn.execute(
                f"SELECT * FROM yerlesimler WHERE id IN ({placeholders})",
                tuple(komsu_ids),
            ).fetchall()
        ]

    conn.close()
    return {
        "yerlesim": dict(y),
        "bagli_yollar": [dict(r) for r in yollar],
        "komsular": komsular,
    }


@app.get("/api/yollar")
def list_yollar(
    durum: Optional[str] = Query(None),
    tip: Optional[str] = Query(None),
    hava_bolgesi: Optional[str] = Query(None),
):
    if durum and durum not in GECERLI_DURUMLAR:
        raise HTTPException(
            status_code=400,
            detail=f"Geçersiz durum: {durum}. Geçerli değerler: acik, riskli, kapali",
        )

    conn = get_conn()
    sql = "SELECT * FROM yollar WHERE 1=1"
    params = []

    if durum:
        sql += " AND durum = ?"
        params.append(durum)
    if tip:
        sql += " AND LOWER(tip) = LOWER(?)"
        params.append(tip)
    if hava_bolgesi:
        sql += " AND LOWER(hava_bolgesi) = LOWER(?)"
        params.append(hava_bolgesi)

    rows = conn.execute(sql, params).fetchall()
    conn.close()
    return [dict(r) for r in rows]


@app.patch("/api/yollar/{yol_id}/durum")
def update_yol_durum(yol_id: str, body: DurumGuncelle):
    if body.durum not in GECERLI_DURUMLAR:
        raise HTTPException(
            status_code=400,
            detail="Geçersiz durum değeri. Yalnızca 'acik', 'riskli', 'kapali' olabilir.",
        )
    if not body.kim.strip() or not body.gerekce.strip():
        raise HTTPException(
            status_code=400,
            detail="'kim' ve 'gerekce' alanları boş bırakılamaz.",
        )

    conn = get_conn()
    yol = conn.execute("SELECT * FROM yollar WHERE id = ?", (yol_id,)).fetchone()
    if not yol:
        conn.close()
        raise HTTPException(status_code=404, detail="Yol bulunamadı.")

    eski_durum = yol["durum"]
    ne_zaman = datetime.now(tr_saati).strftime("%Y-%m-%d %H:%M:%S")
    conn.execute("UPDATE yollar SET durum = ? WHERE id = ?", (body.durum, yol_id))
    conn.execute("""
        INSERT INTO yol_gecmisi (yol_id, kim, ne_zaman, eski_durum, yeni_durum, gerekce)
        VALUES (?, ?, ?, ?, ?, ?)
    """, (yol_id, body.kim.strip(), ne_zaman, eski_durum, body.durum, body.gerekce.strip()))
    conn.commit()
    guncel = conn.execute("SELECT * FROM yollar WHERE id = ?", (yol_id,)).fetchone()
    conn.close()
    return {
        "mesaj": "Yol durumu güncellendi.",
        "yol": dict(guncel),
        "eski_durum": eski_durum,
        "yeni_durum": body.durum,
        "ne_zaman": ne_zaman,
    }


@app.get("/api/yollar/{yol_id}/gecmis")
def get_yol_gecmisi(yol_id: str):
    conn = get_conn()
    yol = conn.execute("SELECT id FROM yollar WHERE id = ?", (yol_id,)).fetchone()
    if not yol:
        conn.close()
        raise HTTPException(status_code=404, detail="Yol bulunamadı.")
    rows = conn.execute(
        "SELECT * FROM yol_gecmisi WHERE yol_id = ? ORDER BY id DESC", (yol_id,)
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


static_dir = Path(__file__).parent / "static"
if static_dir.exists():
    app.mount("/static", StaticFiles(directory=static_dir), name="static")


@app.get("/")
def index():
    return FileResponse(static_dir / "index.html")

def _manuel_durumlar_db() -> dict:
    conn = get_conn()
    try:
        rows = conn.execute("SELECT id, durum FROM yollar").fetchall()
        return {r["id"]: r["durum"] for r in rows}
    finally:
        conn.close()


@app.get("/hava")
def get_hava(ilce: str = Query(...), saat: str = Query(...)):
    hava_verisi = yukle_json("hava.json")
    kayit = hava_bul(hava_verisi, ilce, saat)
    if not kayit:
        raise HTTPException(status_code=404, detail="Hava verisi bulunamadı")
    return kayit


@app.get("/api/risk")
def get_risk(saat: str = Query("07:00")):
    yollar = yukle_json("yollar.json")
    hava_verisi = yukle_json("hava.json")
    manuel = _manuel_durumlar_db()
    return tum_yollari_degerlendir(yollar, hava_verisi, saat, manuel)


@app.get("/api/rota")
def get_rota(
    kaynak: str = Query(...),
    arac: str = Query("standart"),
    saat: str = Query("07:00"),
):
    if arac not in ("standart", "4x4"):
        raise HTTPException(status_code=400, detail="arac 'standart' veya '4x4' olmalı")
    yerlesimler = yukle_json("yerlesimler.json")
    yollar = yukle_json("yollar.json")
    hava_verisi = yukle_json("hava.json")
    manuel = _manuel_durumlar_db()
    return en_yakin_hastane_rota(kaynak, arac, saat, yerlesimler, yollar, hava_verisi, manuel)