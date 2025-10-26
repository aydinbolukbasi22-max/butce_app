# GitHub'a Yayınlama Rehberi

Bu proje şu anda yerel makinede "work" dalında bulunuyor. Aşağıdaki adımlar, değişiklikleri GitHub deposuna göndermek için kullanılabilir.

## 1. GitHub'da yeni bir depo oluşturun
1. https://github.com adresine gidin ve hesabınızla oturum açın.
2. Sağ üstteki **New repository** butonuna tıklayın.
3. Depo için bir ad seçin (örneğin `butce-app`) ve gerekirse açıklama ekleyin.
4. Depoyu **Public** veya **Private** olarak ayarlayın.
5. "Initialize this repository with" bölümünde tüm seçenekleri boş bırakın; README, .gitignore veya lisans dosyası oluşturmayın.
6. **Create repository** butonuna tıklayın.

## 2. Yerel depoda uzak adresi tanımlayın
Yeni oluşturulan depoda, "Quick setup" bölümünde HTTPS veya SSH bağlantısı gösterilir. HTTPS için örnek komut şu şekilde olur:

```bash
git remote add origin https://github.com/<kullanici_adiniz>/<depo_adi>.git
```

SSH kullanıyorsanız, GitHub SSH anahtarınız olduğundan emin olun ve aşağıdaki komutu uygulayın:

```bash
git remote add origin git@github.com:<kullanici_adiniz>/<depo_adi>.git
```

Mevcut bir `origin` uzak adresi varsa ve farklı bir ad kullanmak istemiyorsanız önce silin:

```bash
git remote remove origin
```

## 3. Dalı GitHub'a itin
Depodaki güncel değişiklikleri `work` dalından GitHub'daki aynı adlı dala göndermek için şu komutu çalıştırın:

```bash
git push -u origin work
```

- `-u` parametresi yerel `work` dalını GitHub'daki `work` dalına bağlar; böylece sonraki push/pull işlemlerinde sadece `git push` veya `git pull` yeterli olur.
- Eğer GitHub'da varsayılan dalın `main` olmasını istiyorsanız, önce yerel dalı yeniden adlandırabilirsiniz:

```bash
git branch -m work main
git push -u origin main
```

## 4. Kimlik doğrulaması
- HTTPS ile push yaparken kullanıcı adınız ve erişim belirteci (Personal Access Token) istenir. GitHub artık hesap parolasını kabul etmez; bu yüzden https://github.com/settings/tokens adresinden "classic" token oluşturup kullanın.
- SSH ile push yapmak için `ssh-agent` ve doğru SSH anahtarı yapılandırılmış olmalıdır.

## 5. Yayın sonrası doğrulama
GitHub deposu açıldıktan sonra aşağıdaki kontrol listesini uygulayın:

- Dalın göründüğünü ve son commit mesajının yerel depo ile eşleştiğini doğrulayın.
- "Actions" sekmesinde otomatik bir iş akışı tanımlıysa çalıştığından emin olun.
- README veya proje ayarlarında güncel bilgi gerekiyorsa düzenleyin.

Bu adımlar tamamlandığında, burada yaptığınız tüm değişiklikler GitHub üzerinde yayınlanmış olur.
