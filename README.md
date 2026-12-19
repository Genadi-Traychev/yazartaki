# YazarTakip

Takip ettiğin yazarların yeni yazılarını tek, sade bir sayfada toplar; yeni yazı çıkınca telefonuna bildirim gönderir.

- **Toplama:** GitHub Actions her saat `fetch.py`'yi çalıştırır, yeni yazıları `data.json`'a ekler.
- **Okuma:** `index.html` GitHub Pages'te yayınlanır. Reklam yok, sadece başlık, kısa özet ve tarih. Tıkladığın yazı orijinal sitede açılır ve "okundu" olarak işaretlenir (okundu bilgisi senin tarayıcında tutulur).
- **Bildirim:** Ücretsiz [ntfy](https://ntfy.sh) uygulamasıyla telefona anlık bildirim.

## Kurulum (yaklaşık 10 dakika)

1. **Repo oluştur:** GitHub'da yeni bir repo aç (ör. `yazartakip`) ve bu klasördeki tüm dosyaları yükle. `.github/workflows/fetch.yml` dosyasının da yüklendiğinden emin ol (gizli klasör olduğu için gözden kaçabilir).
2. **Actions'a yazma izni ver:** Settings → Actions → General → *Workflow permissions* → **Read and write permissions** → Save.
3. **Pages'i aç:** Settings → Pages → *Source:* **Deploy from a branch** → Branch: `main`, klasör: `/ (root)` → Save.
   Sayfan birkaç dakika içinde `https://<kullanıcı-adın>.github.io/yazartakip/` adresinde açılır.
4. **Bildirimleri kur:**
   - Telefona **ntfy** uygulamasını indir (App Store / Google Play).
   - Uygulamada "+" ile bir konu (topic) oluştur. Adı tahmin edilemez olsun, ör. `yazartakip-k7m2q9x4`. (Konu adını bilen herkes bildirimlerini görebilir.)
   - GitHub'da Settings → Secrets and variables → Actions → **New repository secret** → Ad: `NTFY_TOPIC`, Değer: konu adın.
5. **İlk çalıştırma:** Actions sekmesi → *Yazilari topla* → **Run workflow**. İlk çalıştırmada mevcut yazılar sessizce kaydedilir; bundan sonra çıkan her yeni yazı için bildirim gelir.

Telefonda sayfayı açıp tarayıcı menüsünden **Ana Ekrana Ekle** dersen uygulama gibi açılır.

## Yazar ekleme

Sayfanın sağ üstündeki **Yazarlar** düğmesine bas.

1. **İlk sefer:** "GitHub bağlantısı" bölümüne repo adını (ör. `kullanici-adi/yazartakip`) ve bir anahtar (token) gir, **Kaydet** de. Anahtarın nasıl alınacağı aynı bölümde "Anahtar nasıl alınır?" altında yazıyor. Kısaca: fine-grained token, yalnızca bu repo, izinler **Contents: Read and write** ve **Actions: Read and write**. Anahtar sadece o tarayıcıda saklanır, her cihazda bir kez girmen gerekir.
2. **Yazar eklemek için** yazarın adını ve yazılarının listelendiği sayfanın adresini yapıştırıp **Ekle** de. Yazıları birkaç dakika içinde gelir.
   - Gazete köşe yazarı: yazarın "tüm yazıları" / profil sayfası (BirGün için doğru ayar kendiliğinden seçilir)
   - Substack: yazarın herhangi bir sayfası, ör. `https://ornek.substack.com`
   - Medium: `https://medium.com/@kullaniciadi`
   - Blog: blog adresi ya da `/feed` adresi
3. **Kaldırmak için** listede yazarın yanındaki **Kaldır**'a bas.

Aynı adla ikinci bir adres eklersen, o yazarın ikinci kaynağı olarak eklenir (yazar iki yerde yazıyorsa).

İstersen `sources.json` dosyasını GitHub'da elle de düzenleyebilirsin.

### Yanlış bağlantılar geliyorsa

`auto` modu yazar sayfasındaki bağlantılardan yazara ait olanları tahmin eder. Bazen menü bağlantıları ya da başka haberler karışabilir. O zaman kaynağa bir `match` ekle; adres bu kalıba uyanlar alınır:

```json
{ "type": "auto", "url": "https://halktv.com.tr/yazar/bahadir-ozgur-33740", "match": "/bahadir-ozgur/" }
```

Bilgisayarında denemek için:

```bash
pip install -r requirements.txt
python fetch.py --test https://halktv.com.tr/yazar/bahadir-ozgur-33740
```

Bu komut sayfada bulunan yazıları listeler; doğru görünüyorsa tamamdır.

## Sorun giderme

- **Sayfanın üstünde "ulaşılamadı" uyarısı:** Site, GitHub sunucularından gelen isteği engellemiş olabilir. Actions sekmesindeki son çalıştırmanın günlüğünde hata mesajı görünür.
- **Saat başı tam çalışmıyor:** GitHub zamanlanmış işleri yoğunlukta birkaç dakika ile bir saat arası geciktirebilir.
- **Okundu bilgisi:** Her cihazın tarayıcısında ayrı tutulur. Telefonda okuduğun, bilgisayarda okunmamış görünür.
