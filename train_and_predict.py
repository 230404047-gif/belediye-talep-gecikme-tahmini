from datetime import datetime
import joblib
import pandas as pd
from sqlalchemy import create_engine, text
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.metrics import accuracy_score, precision_score, recall_score, f1_score, classification_report
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

dbAdresi = "postgresql+psycopg2://postgres:admin@localhost:5432/CityHall"
veritabaniMotoru = create_engine(dbAdresi)

kategorikSutunlar = ["ilce", "birim", "basvuru_kanali"]
sayisalSutunlar = ["oncelik_seviyesi", "gecmis_talep_sayisi", "mudahale_suresi_saat"]
kullanilacakOzellikler = kategorikSutunlar + sayisalSutunlar


def modelEgitVeKaydet():
    with veritabaniMotoru.connect() as baglanti:
        veriTablosu = pd.read_sql(text("""
            SELECT talep_id, ilce, birim, basvuru_kanali,
                   oncelik_seviyesi, gecmis_talep_sayisi,
                   mudahale_suresi_saat, gecikti_mi
            FROM vatandas_talepleri
            WHERE gecikti_mi IS NOT NULL
        """), baglanti)

    girdiVerisi = veriTablosu[kullanilacakOzellikler]
    hedefVerisi = veriTablosu["gecikti_mi"].astype(int)
    talepIdListesi = veriTablosu["talep_id"]

    egitimGirdisi, testGirdisi, egitimHedefi, testHedefi, _, testIdListesi = train_test_split(
        girdiVerisi, hedefVerisi, talepIdListesi, test_size=0.20, random_state=42, stratify=hedefVerisi
    )

    onIslemeAdimi = ColumnTransformer(
        transformers=[
            ("sayisal", Pipeline([
                ("eksikDoldur", SimpleImputer(strategy="median")),
                ("olcekle", StandardScaler()),
            ]), sayisalSutunlar),
            ("kategorik", Pipeline([
                ("eksikDoldur", SimpleImputer(strategy="most_frequent")),
                ("kodla", OneHotEncoder(handle_unknown="ignore")),
            ]), kategorikSutunlar),
        ]
    )

    egitimModeli = Pipeline([
        ("onIsleme", onIslemeAdimi),
        ("siniflandirici", RandomForestClassifier(n_estimators=100, random_state=42)),
    ])

    egitimModeli.fit(egitimGirdisi, egitimHedefi)

    tahminSonuclari = egitimModeli.predict(testGirdisi)
    tahminOlasiliklari = egitimModeli.predict_proba(testGirdisi)[:, 1]

    print("Model Performans Sonuclari")
    print(f"Dogruluk (Accuracy)  : {accuracy_score(testHedefi, tahminSonuclari):.4f}")
    print(f"Kesinlik (Precision) : {precision_score(testHedefi, tahminSonuclari):.4f}")
    print(f"Duyarlilik (Recall)  : {recall_score(testHedefi, tahminSonuclari):.4f}")
    print(f"F1 Skoru (F1-Score)  : {f1_score(testHedefi, tahminSonuclari):.4f}")
    print(classification_report(testHedefi, tahminSonuclari, target_names=["Zamaninda", "Gecikti"]))

    joblib.dump(egitimModeli, "gecikme_modeli.joblib")
    print("Model gecikme_modeli.joblib dosyasina kaydedildi.")

    suAn = datetime.now()
    veritabaniKayitlari = []
    for talepId, tahminDegeri, olasilikDegeri in zip(testIdListesi, tahminSonuclari, tahminOlasiliklari):
        veritabaniKayitlari.append({
            "talep_id": int(talepId),
            "gecikme_tahmini": bool(tahminDegeri == 1),
            "gecikme_olasiligi": round(float(olasilikDegeri), 4),
            "model_adi": "RandomForestClassifier",
            "tahmin_zamani": suAn,
        })

    with veritabaniMotoru.begin() as baglanti:
        baglanti.execute(text("TRUNCATE TABLE gecikme_tahminleri RESTART IDENTITY;"))
        baglanti.execute(text("""
            INSERT INTO gecikme_tahminleri (
                talep_id, gecikme_tahmini, gecikme_olasiligi, model_adi, tahmin_zamani
            )
            VALUES (
                :talep_id, :gecikme_tahmini, :gecikme_olasiligi, :model_adi, :tahmin_zamani
            )
        """), veritabaniKayitlari)

    print(f"{len(veritabaniKayitlari)} adet tahmin gecikme_tahminleri tablosuna yazildi.")


if __name__ == "__main__":
    modelEgitVeKaydet()
