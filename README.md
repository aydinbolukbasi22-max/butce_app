# Kişisel Bütçe Takip Uygulaması

## Proje Tanıtımı
Flask tabanlı bu uygulama, bireysel finans hareketlerini tek bir yerden yönetmek için geliştirilmiştir. Gelir ve giderlerin yanı sıra yatırım pozisyonları ile birikim hedeflerini takip etmeyi kolaylaştırır.

## Özellikler
- Gelir ve gider kayıtları ekleme, düzenleme ve silme
- Birikim hedefleri tanımlama, aktarım geçmişini inceleme
- Cüzdan (hesap) yönetimi ve hesaplar arası transferler
- Yatırım varlıkları ve pozisyonlarını takip etme
- Grafikler, filtreleme ve CSV dışa aktarma raporları
- Kullanıcı hesabı açma ve güvenli giriş/çıkış akışı

## Klasör Yapısı
- `app/`: Flask uygulamasının ana kodları, blueprint'ler ve modeller
- `templates/`: Arayüzde kullanılan Jinja2 şablonları (app/templates içinde)
- `static/`: Statik varlıklar (CSS, JS, görseller) – gerektiğinde oluşturulur
- `instance/`: Yerel konfigurasyon ve SQLite veritabanı dosyaları için
- `migrations/`: Alembic migrasyon betikleri

## Kurulum Adımları
```bash
python -m venv venv
source venv/bin/activate  # Windows için: venv\Scripts\activate
pip install -r requirements.txt
python run.py
```

## Kullanım
- Giriş yaptıktan sonra sol menüden ana sayfa, gelir/gider ekleme, hedef yönetimi, cüzdanlar ve yatırımlar gibi panellere erişebilirsiniz.
- Hedef aktarımı yaparken kaynak cüzdanı seçip tutarı girin; uygulama cüzdan bakiyesini otomatik günceller.
- Raporlar sekmesinden gelir/gider, cüzdan ve hedef verilerini CSV olarak dışa aktarabilirsiniz.

## Geliştirme Önerileri
- Tekrarlayan işlemler ve bildirim sisteminin genişletilmesi
- Çoklu para birimi ve gerçek zamanlı döviz kuru entegrasyonu
- Mobil cihazlar için PWA deneyiminin iyileştirilmesi

## Dağıtım Notu
- Lokal geliştirme: `URL_PREFIX="" python run.py`
- Nginx arkasında Gunicorn ile alt yolda çalıştırma: `URL_PREFIX="/butce" gunicorn -w 3 -b unix:/opt/butce_app/butce.sock run:app`
