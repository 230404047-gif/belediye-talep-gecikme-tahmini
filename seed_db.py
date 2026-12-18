import random
from datetime import datetime, timedelta
from sqlalchemy import create_engine, text

dbAdresi = "postgresql+psycopg2://postgres:admin@localhost:5432/CityHall"
veritabaniMotoru = create_engine(dbAdresi)

ilceListesi = ["Kadıköy", "Beşiktaş", "Fatih", "Üsküdar", "Şişli", "Bakırköy", "Beyoğlu"]
birimListesi = ["Temizlik", "Altyapı", "Zabıta", "Ulaşım", "Park-Bahçe"]
kanalListesi = ["Mobil", "Web", "Telefon", "BeyazMasa"]

hedefSureSozlugu = {
    1: 48.0,
    2: 24.0,
    3: 12.0,
}


def tabloKurVeVeriEkle(kayitSayisi=1500):
    with veritabaniMotoru.begin() as baglanti:
        baglanti.execute(text("""
            DROP TABLE IF EXISTS sla_predictions, citizen_requests,
                                 gecikme_tahminleri, vatandas_talepleri CASCADE;
        """))

        baglanti.execute(text("""
            CREATE TABLE vatandas_talepleri (
                talep_id SERIAL PRIMARY KEY,
                ilce VARCHAR(50) NOT NULL,
                birim VARCHAR(50) NOT NULL,
                basvuru_kanali VARCHAR(50) NOT NULL,
                oncelik_seviyesi INTEGER NOT NULL,
                gecmis_talep_sayisi INTEGER NOT NULL,
                mudahale_suresi_saat DOUBLE PRECISION NOT NULL,
                gecikti_mi BOOLEAN,
                olusturulma_zamani TIMESTAMP NOT NULL
            );
        """))

        baglanti.execute(text("""
            CREATE TABLE gecikme_tahminleri (
                tahmin_id SERIAL PRIMARY KEY,
                talep_id INTEGER NOT NULL REFERENCES vatandas_talepleri(talep_id) ON DELETE CASCADE,
                gecikme_tahmini BOOLEAN NOT NULL,
                gecikme_olasiligi DOUBLE PRECISION NOT NULL,
                model_adi VARCHAR(100) NOT NULL,
                tahmin_zamani TIMESTAMP NOT NULL
            );
        """))

        baglanti.execute(text("CREATE INDEX idx_talep_ilce_birim ON vatandas_talepleri (ilce, birim);"))
        baglanti.execute(text("CREATE INDEX idx_tahmin_zaman ON gecikme_tahminleri (tahmin_zamani DESC);"))

        eklenecekKayitlar = []
        suAn = datetime.now()

        for _ in range(kayitSayisi):
            secilenIlce = random.choice(ilceListesi)
            secilenBirim = random.choice(birimListesi)
            secilenKanal = random.choice(kanalListesi)
            oncelikDegeri = random.choices([1, 2, 3], weights=[0.35, 0.45, 0.20])[0]
            gecmisTalepSayisi = random.randint(0, 12)

            hedefSaat = hedefSureSozlugu[oncelikDegeri]
            temelSure = random.uniform(2.0, hedefSaat * 1.45)

            if secilenBirim in ["Altyapı", "Ulaşım"]:
                temelSure += random.uniform(2.0, 5.0)
            if secilenIlce in ["Fatih", "Şişli", "Beyoğlu"]:
                temelSure += random.uniform(1.0, 3.5)

            mudahaleSuresi = round(temelSure, 2)
            ekSapma = (gecmisTalepSayisi * 0.2) + random.uniform(-1.5, 1.5)
            geciktiMi = (mudahaleSuresi + ekSapma) > hedefSaat
            olusturmaZamani = suAn - timedelta(days=random.randint(1, 90), hours=random.randint(0, 23))

            eklenecekKayitlar.append({
                "ilce": secilenIlce,
                "birim": secilenBirim,
                "basvuru_kanali": secilenKanal,
                "oncelik_seviyesi": oncelikDegeri,
                "gecmis_talep_sayisi": gecmisTalepSayisi,
                "mudahale_suresi_saat": mudahaleSuresi,
                "gecikti_mi": geciktiMi,
                "olusturulma_zamani": olusturmaZamani,
            })

        baglanti.execute(text("""
            INSERT INTO vatandas_talepleri (
                ilce, birim, basvuru_kanali, oncelik_seviyesi,
                gecmis_talep_sayisi, mudahale_suresi_saat, gecikti_mi, olusturulma_zamani
            )
            VALUES (
                :ilce, :birim, :basvuru_kanali, :oncelik_seviyesi,
                :gecmis_talep_sayisi, :mudahale_suresi_saat, :gecikti_mi, :olusturulma_zamani
            )
        """), eklenecekKayitlar)

    print(f"Tamamlandi. Tablolar kuruldu ve {kayitSayisi} kayit eklendi.")


if __name__ == "__main__":
    tabloKurVeVeriEkle()
