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
- **Akıllı Finansal Öngörüler:** Nakit akışı tahminleri, bütçe uyarıları ve hedef tamamlama süreleri otomatik olarak hesaplanır.
- **Dış Sistem Entegrasyonları:** Banka veya borsa verilerini CSV aracılığıyla içe aktarma ve gerçek işlemlere dönüştürme desteği sunar.
- **Bildirim Merkezi:** Bütçe eşiklerini aşma, otomatik hedef transferleri ve tekrarlayan işlemler için uygulama içi uyarılar sağlar.
- **PWA ve Çevrimdışı Destek:** Manifest ve servis çalışanı sayesinde uygulama ana ekrana eklenebilir, temel sayfalar çevrimdışı erişilebilir.
- **Güvenlik Geliştirmeleri:** TOTP tabanlı iki aşamalı doğrulama ve yedek kodlar ile hesap güvenliği artırılır.
- **Paylaşımlı Kullanım:** Aile veya ekip üyeleriyle veri paylaşımına izin veren rol tabanlı erişim sistemi mevcuttur.
- **Geliştirici API'si:** Kullanıcılar kişisel API anahtarları oluşturup özet verileri JSON formatında tüketebilir.

## 3. Klasör Yapısı
- **`app/`** – Flask uygulamasının çekirdeği; blueprint tanımları, modeller ve fabrika fonksiyonu burada bulunur.
  - **`auth/`** – Kullanıcı kayıt ve oturum açma işlemlerini yöneten blueprint.
  - **`templates/`** – HTML şablonları (örn. `index.html`, `yatirimlar.html`, `login.html`).
- **`templates/`** – Uygulama şablonları `app/templates/` altında tutulur; geliştirme sırasında ayrı bir şablon dizini kullanmak isteyenler için referans dizindir.
- **`static/`** – CSS, JS, manifest ve servis çalışanı dosyalarını barındırır; PWA ve önbellekleme için kullanılır.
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

### 5.1 Navigasyon ve Yeni Paneller
Sol menüde yer alan bağlantılar aşağıdaki modüllere erişmenizi sağlar:

- **🧠 Öngörüler (`/ongoruler`):** Nakit akışı tahminleri, hedefe ulaşma tarihleri ve yaklaşan tekrarlayan işlemler özetlenir.
- **🌐 Entegrasyonlar (`/entegrasyonlar`):** Banka/borsa hesaplarını kaydedebilir, CSV içe aktarıp hareketleri otomatik oluşturabilirsiniz.
- **🔔 Bildirimler (`/bildirimler`):** Uygulama içi uyarıları görüntüleyebilir, e-posta/SMS/push tercihlerini güncelleyebilirsiniz.
- **🛡️ Güvenlik (`/guvenlik`):** İki aşamalı doğrulama (TOTP) ve yedek kod yönetimi bu panelde bulunur.
- **👥 Paylaşım (`/paylasim`):** Aile/ekip üyelerine rol bazlı erişim verebilir veya kaldırabilirsiniz.
- **🧩 Geliştirici (`/gelistirici`):** Kişisel API anahtarları oluşturup `GET /api/v1/summary` uç noktasını test edebilirsiniz.
- **♻️ Tekrarlayan İşlemler (`/tekrarlayan`):** Planlı gelir/gider şablonlarını yönetebilir ve bir sonraki çalıştırma tarihlerini görebilirsiniz.
- **📏 Bütçe Limitleri (`/butceler`):** Kategori bazında harcama limitlerini tanımlayıp aşım durumlarını takip edebilirsiniz.

Eğer bu bağlantıları görmüyorsanız `app/templates/base.html` dosyasının güncel sürümünü deploy ettiğinizden ve son Alembic migrasyonlarını (`python run.py`) başarıyla çalıştırdığınızdan emin olun.

### 5.2 Güvenlik, Paylaşım ve API Anahtarları

- **İki Aşamalı Doğrulama:** `/guvenlik` ekranından TOTP kurulumu başlatılabilir, doğrulama kodu onaylandıktan sonra yedek kodlar indirilip gerektiğinde yenilenebilir.
- **Paylaşım Yönetimi:** `/paylasim` ekranında kullanıcı adını girerek görüntüleme/düzenleme rolleri tanımlayabilir, dilediğinizde erişimi kaldırabilirsiniz.
- **API Anahtarı Oluşturma:** `/gelistirici` paneli yeni anahtarlar üretip bunların durumunu listeler; oluşan anahtar `X-API-KEY` başlığıyla `GET /api/v1/summary` çağrısında kullanılabilir.

### 5.3 Otomasyon ve Entegrasyonlar

- **Tekrarlayan İşlemler:** `/tekrarlayan` sayfasındaki şablonlar çalıştırıldıkça kayıtlar otomatik oluşturulur; pasifleştirildiğinde tekrar tetiklenmez.
- **Kategori Bütçeleri:** `/butceler` panelinden limit ve uyarı yüzdesi belirleyerek aşım durumlarını öngörüler ekranında takip edebilirsiniz.
- **CSV İçe Aktarım:** `/entegrasyonlar` ekranında banka/borsa hareketlerini `date, amount, type, category, description` başlıklarını içeren CSV dosyalarıyla ekleyip ister doğrudan işlem kaydı oluşturabilir ister sadece kayıt tutabilirsiniz.

### 5.4 PWA (Opsiyonel)

- **Varsayılan Durum:** Bağlantı kesilmesi yaşamamak için servis çalışanı devre dışı bırakılmıştır. Bu sayede geliştirme sırasında sayfalar anlık olarak yenilenir.
- **Aktifleştirme:** Çevrimdışı önbellekleme ve ana ekrana ekleme özelliklerini kullanmak isterseniz sunucuyu `ENABLE_PWA=1 python run.py` komutuyla başlatın. Bu değişiklik, `app/templates/base.html` dosyasındaki PWA bileşenlerinin yüklenmesini sağlar.
- **Devre Dışı Bırakıldığında Temizlik:** PWA kapalıyken (varsayılan durum) tarayıcıda daha önce kayıtlı servis çalışanları otomatik olarak silinir; bu sayede sık bağlantı kopması veya eski önbelleklerin kullanılması engellenir.

## 6. Geliştirme Önerileri
- **Makine Öğrenimi Tabanlı Öneriler:** Kullanıcı davranışını analiz ederek birikim hedefleri veya yatırım dağılımı için kişiselleştirilmiş öneriler sunulabilir.
- **Gerçek Zamanlı API Entegrasyonları:** Açık bankacılık ve borsa API’leriyle otomatik veri senkronizasyonu yapılabilir.
- **Gelişmiş Bildirim Kanalları:** SMS, e-posta ve mobil push servisleriyle çok kanallı uyarı sistemi genişletilebilir.
- **Rapor Otomasyonu:** PDF/Excel çıktıları ve zamanlanmış e-posta raporlarıyla yöneticilere düzenli özetler gönderilebilir.
