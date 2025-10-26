# Kişisel Bütçe Takip Uygulaması

## 1. Proje Tanıtımı
Bu proje, bireylerin gelir ve giderlerini düzenli olarak takip edebilmeleri, hedeflerine ulaşma sürecini izleyebilmeleri ve yatırım portföylerini yönetebilmeleri için geliştirilen Flask tabanlı bir kişisel bütçe uygulamasıdır. Uygulama, kullanıcıların finansal durumlarını tek bir panel üzerinden görselleştirerek daha bilinçli kararlar almalarını amaçlar.

## 2. Özellikler
- **Gelir-Gider Yönetimi:** Kullanıcılar farklı cüzdanlara bağlı gelir ve gider hareketleri ekleyebilir, anasayfada toplam gelir, gider ve bakiye özetini görüntüleyebilir.
- **Yatırım Takibi ve Analitiği:** Hisse, fon veya kripto gibi varlıklar için pozisyon oluşturma, fiyat geçmişi kaydetme, anlık değerleme ve portföy performans özetlerini gösterir.
- **Tekrarlayan İşlemler:** Gelir/gider şablonları oluşturup otomatik olarak ana tabloya işlenmesini sağlar; yaklaşan planlar ana panelde listelenir.
- **Kategori Bazlı Bütçeler:** Belirlenen kategori ve dönemler için limit takip eder, uyarı eşikleri ile aşım risklerini vurgular.
- **Hedef Planlama:** Birikim hedefleri tanımlanabilir, hedeflere transfer yapılabilir ve geçmiş hedef hareketleri arşivlenebilir.
- **Otomatik Hedef Kuralları:** Gelirlerin belirli yüzdelerini hedef hesaplarına yönlendirir ve cüzdan bakiyelerini buna göre dengeler.
- **Grafiksel Analiz:** Gelir-gider dağılımları ve dönemsel karşılaştırmalar için grafik ekranı sunar.
- **Çoklu Para Birimi Desteği:** Baz para birimi seçimi, cüzdan/pozisyon para birimlerini dönüştürme ve manuel döviz kuru yönetimi içerir.
- **Gelişmiş Raporlama ve Dışa Aktarım:** Portföy zaman çizelgesi, bütçe durumu ve tekrarlayan işlem özetlerini sunar; veriler CSV formatında indirilebilir.
- **Kullanıcı Girişi:** Flask-Login ile yetkilendirme ve kimlik doğrulama sağlanır; kişisel veriler kullanıcı bazında ayrıştırılır.

## 3. Klasör Yapısı
- **`app/`** – Flask uygulamasının çekirdeği; blueprint tanımları, modeller ve fabrika fonksiyonu burada bulunur.
  - **`auth/`** – Kullanıcı kayıt ve oturum açma işlemlerini yöneten blueprint.
  - **`templates/`** – HTML şablonları (örn. `index.html`, `yatirimlar.html`, `login.html`).
- **`templates/`** – Uygulama şablonları `app/templates/` altında tutulur; geliştirme sırasında ayrı bir şablon dizini kullanmak isteyenler için referans dizindir.
- **`static/`** – CSS, JS ve görsel dosyaları barındırmak için ayrılmış dizin. Projede henüz kullanılmıyorsa oluşturularak varlıklar eklenebilir.
- **`instance/`** – Ortama özel yapılandırmalar ve SQLite veritabanı (`bütçe.db`) burada saklanır; sürüm kontrolü dışında tutulması önerilir.
- **`migrations/`** – Alembic tabanlı veritabanı şema değişiklikleri (migration betikleri ve konfigürasyon dosyaları) içerir.

## 4. Kurulum Adımları
1. Depoyu klonlayın ve proje dizinine gidin.
2. Sanal ortam oluşturun:
   ```bash
   python -m venv venv
   ```
3. Sanal ortamı etkinleştirin ve bağımlılıkları yükleyin:
   ```bash
   source venv/bin/activate  # Windows PowerShell için: .\\venv\\Scripts\\Activate.ps1
   pip install -r requirements.txt  # Dosya mevcut değilse Flask, Flask-Login, Flask-Migrate, SQLAlchemy vb. paketleri manuel kurun.
   ```
4. Gerekli veritabanı tablolarını oluşturmak için migrasyonları çalıştırarak uygulamayı başlatın:
   ```bash
   python run.py
   ```
   Flask gelişim sunucusu `http://127.0.0.1:5000` adresinde çalışacaktır.

## 5. Kullanım
- **Giriş Ekranı:** Uygulama açıldığında kullanıcılar giriş yapabilir veya yeni bir hesap oluşturabilir.
- **Ana Panel:** Giriş yaptıktan sonra son işlemler, gelir-gider özeti ve hedef durumu görüntülenir.
- **Veri Girişi:** "Ekle" sayfasından yeni gelir/gider hareketleri eklenebilir; "Yatırımlar" bölümünden varlık, pozisyon ve işlem kayıtları yönetilir.
- **Raporlama ve Grafikler:** "Rapor" ve "Grafikler" sayfaları, finansal verilerin görsel analizini sunar.

## 6. Geliştirme Önerileri
- **Bildirim Servisleri:** Tekrarlayan işlemler veya bütçe aşımı için e-posta / push bildirimleri tanımlanabilir.
- **Otomatik Kur Güncellemeleri:** TCMB veya üçüncü parti servislerden kur verisi çekilerek dönüşümler güncellenebilir.
- **PDF ve Excel Çıktıları:** Rapor sayfasındaki özetler PDF/Excel olarak dışa aktarılabilir, zamanlanmış rapor gönderimleri eklenebilir.
- **Paylaşımlı Hesaplar:** Aile bireylerinin aynı bütçe üzerinde çalışabilmesi için çok kullanıcı destekli izin sistemi geliştirilebilir.
