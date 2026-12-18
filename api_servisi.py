from datetime import datetime
import joblib
import pandas as pd
import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from sqlalchemy import create_engine, text

dbAdresi = "postgresql+psycopg2://postgres:admin@localhost:5432/CityHall"
veritabaniMotoru = create_engine(dbAdresi)

yukluModel = joblib.load("gecikme_modeli.joblib")

hedefSureSozlugu = {
    1: 48.0,
    2: 24.0,
    3: 12.0,
}

uygulama = FastAPI(title="Belediye Talep Gecikme Tahmin Servisi")

uygulama.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


class YeniTalepModeli(BaseModel):
    ilce: str = Field(default="Kadıköy", description="Kadıköy, Beşiktaş, Fatih, Üsküdar, Şişli, Bakırköy, Beyoğlu")
    birim: str = Field(default="Altyapı", description="Temizlik, Altyapı, Zabıta, Ulaşım, Park-Bahçe")
    basvuru_kanali: str = Field(default="Mobil", description="Mobil, Web, Telefon, BeyazMasa")
    oncelik_seviyesi: int = Field(default=3, ge=1, le=3, description="1: Düşük (48s), 2: Normal (24s), 3: Acil (12s)")
    gecmis_talep_sayisi: int = Field(default=2, ge=0, description="Vatandaşın önceki talep sayısı")
    mudahale_suresi_saat: float = Field(default=18.5, ge=0, description="Tahmini veya geçen müdahale süresi (saat)")


@uygulama.post("/tahmin")
def gecikmeTahminEt(gelenTalep: YeniTalepModeli):
    talepVerisi = {
        "ilce": gelenTalep.ilce,
        "birim": gelenTalep.birim,
        "basvuru_kanali": gelenTalep.basvuru_kanali,
        "oncelik_seviyesi": gelenTalep.oncelik_seviyesi,
        "gecmis_talep_sayisi": gelenTalep.gecmis_talep_sayisi,
        "mudahale_suresi_saat": gelenTalep.mudahale_suresi_saat,
    }

    tekSatirVeri = pd.DataFrame([talepVerisi])
    gecikmeOlasiligi = float(yukluModel.predict_proba(tekSatirVeri)[0][1])
    gecikecekMi = gecikmeOlasiligi >= 0.50
    suAn = datetime.now()

    with veritabaniMotoru.begin() as baglanti:
        yeniTalepId = baglanti.execute(text("""
            INSERT INTO vatandas_talepleri (
                ilce, birim, basvuru_kanali, oncelik_seviyesi,
                gecmis_talep_sayisi, mudahale_suresi_saat, gecikti_mi, olusturulma_zamani
            )
            VALUES (
                :ilce, :birim, :basvuru_kanali, :oncelik_seviyesi,
                :gecmis_talep_sayisi, :mudahale_suresi_saat, NULL, :olusturulma_zamani
            )
            RETURNING talep_id
        """), {**talepVerisi, "olusturulma_zamani": suAn}).scalar()

        baglanti.execute(text("""
            INSERT INTO gecikme_tahminleri (
                talep_id, gecikme_tahmini, gecikme_olasiligi, model_adi, tahmin_zamani
            )
            VALUES (
                :talep_id, :gecikme_tahmini, :gecikme_olasiligi, :model_adi, :tahmin_zamani
            )
        """), {
            "talep_id": yeniTalepId,
            "gecikme_tahmini": gecikecekMi,
            "gecikme_olasiligi": round(gecikmeOlasiligi, 4),
            "model_adi": "RandomForestClassifier",
            "tahmin_zamani": suAn,
        })

    return {
        "talep_id": yeniTalepId,
        "hedef_sure_saat": hedefSureSozlugu[gelenTalep.oncelik_seviyesi],
        "karar": "GECİKECEK (Riskli)" if gecikecekMi else "ZAMANINDA ÇÖZÜLECEK",
        "gecikme_tahmini": gecikecekMi,
        "gecikme_olasiligi_yuzde": round(gecikmeOlasiligi * 100, 2),
        "tahmin_zamani": suAn.strftime("%Y-%m-%d %H:%M:%S"),
    }


@uygulama.get("/son-tahminler")
def sonTahminleriGetir():
    with veritabaniMotoru.connect() as baglanti:
        kayitSatirlari = baglanti.execute(text("""
            SELECT
                gt.tahmin_id,
                gt.talep_id,
                vt.ilce,
                vt.birim,
                vt.oncelik_seviyesi,
                vt.mudahale_suresi_saat,
                gt.gecikme_tahmini,
                gt.gecikme_olasiligi,
                gt.tahmin_zamani
            FROM gecikme_tahminleri gt
            JOIN vatandas_talepleri vt ON gt.talep_id = vt.talep_id
            ORDER BY gt.tahmin_id DESC
            LIMIT 10
        """)).mappings().all()

    sonucListesi = []
    for satir in kayitSatirlari:
        sonucListesi.append({
            "tahmin_id": satir["tahmin_id"],
            "talep_id": satir["talep_id"],
            "ilce": satir["ilce"],
            "birim": satir["birim"],
            "oncelik_seviyesi": satir["oncelik_seviyesi"],
            "mudahale_suresi_saat": satir["mudahale_suresi_saat"],
            "karar": "GECİKECEK" if satir["gecikme_tahmini"] else "ZAMANINDA ÇÖZÜLECEK",
            "gecikme_olasiligi_yuzde": round(satir["gecikme_olasiligi"] * 100, 2),
            "tahmin_zamani": satir["tahmin_zamani"].strftime("%Y-%m-%d %H:%M:%S"),
        })
    return sonucListesi


if __name__ == "__main__":
    uvicorn.run(uygulama, host="127.0.0.1", port=8000)
