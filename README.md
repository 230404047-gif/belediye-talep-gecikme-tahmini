# Belediye Talep Gecikme Tahmin Sistemi

Bu proje PostgreSQL ve makine ogrenmesi (Random Forest) entegrasyonu ile vatandas taleplerinin gecikme riskini tahmin eder ve sonuclari tekrar veritabanina kaydeder.

## Kurulum ve Calistirma

1. PostgreSQL veritabanini Docker ile ayaga kaldirin:
   docker compose up -d

2. Gerekli kutuphaneleri kurun:
   pip install -r requirements.txt

3. Tablolari olusturup ornek verileri ekleyin:
   python seed_db.py

4. Modeli egitip tahmin sonuclarini veritabanina kaydedin:
   python train_and_predict.py

5. API servisini baslatin:
   python api_servisi.py

API baslatildiginda http://127.0.0.1:8000/docs adresinden test edilebilir.
https://github.com/230404047-gif/belediye-talep-gecikme-tahmini.git
