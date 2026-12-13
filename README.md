# rasify

YouTube linklerini topluca MP3'e çeviren küçük bir web uygulaması. Linkleri yapıştır,
"Dönüştür"e bas, hepsini tek ZIP olarak indir. Bilgisayarında Docker içinde çalışır,
hiçbir veri dışarıya gönderilmez (sadece YouTube'a bağlanır).

- Birden fazla link veya playlist (en fazla 50 video)
- 192 kbps MP3, kapak resmi ve şarkı bilgileri gömülü
- Satır satır canlı ilerleme, tek tek veya ZIP olarak indirme
- Dosyalar indirildikten 30 dakika sonra kendiliğinden silinir
- Aynı Wi-Fi'daki telefondan da açılabilir

Geliştirici: **Rasim Tuzluoğlu** — [github.com/Rasimtuzluoglu](https://github.com/Rasimtuzluoglu)

## Ekran görüntüleri

![rasify — açık tema](docs/screenshot-light.png)

![rasify — koyu tema](docs/screenshot-dark.png)

---

## 1. İlk kurulum (Windows)

### Arkadaşına kurulum — tek dosya

Docker Desktop kuruluysa tek dosya yeterli: **`install/rasify-kur.bat`**

1. Dosyayı arkadaşına gönder, çift tıklasın.
2. Betik dosyaları GitHub'dan indirir, `C:\Users\<kullanıcı>\rasify` klasörüne kurar,
   masaüstüne **rasify** kısayolu ekler ve uygulamayı açar.
3. İlk seferde imaj derlenir (2-4 dk, internet gerekir). Sonraki açılışlar saniyeler sürer.

Docker kurulu değilse indirme sayfasını açar; kurduktan sonra dosyayı tekrar çalıştırması
yeterli. Betik, 8765 portu doluysa kendiliğinden 8766/8767'ye geçer.

**Çevrimdışı kurulum:** Bu klasörde `docker save rasify:latest -o rasify-image.tar`
çalıştır, oluşan dosyayı `.bat`'ın yanına koy. Betik imajı yükler, derleme yapmaz.

### Elle kurulum

1. [Docker Desktop](https://www.docker.com/products/docker-desktop/) indir ve kur.
   Kurulum sırasında "Use WSL 2" seçeneğini işaretli bırak.
2. Kurulum bitince bilgisayarı yeniden başlat.
3. Docker Desktop'ı aç, sol alttaki simge **yeşil** olana kadar bekle.
4. Bu klasörü bilgisayarına kopyala (örn. `C:\rasify`).
5. `start.bat` dosyasına çift tıkla.

İlk açılışta imaj oluşturulur, 2-4 dakika sürebilir. Sonrasında tarayıcı
otomatik olarak **http://localhost:8765** adresini açar.

> macOS / Linux: `./start.sh` (ilk seferde `chmod +x start.sh update.sh`).

## 2. Kullanım

1. Textarea'ya YouTube linklerini yapıştır. Alt alta, yan yana, virgülle veya bir
   paragrafın içinde olabilir; metnin içinden tüm linkler ayıklanır.
   `youtu.be`, `shorts`, `music.youtube` ve playlist linkleri çalışır.
2. **Dönüştür**.
3. Her satırda durum görünür: Sırada → İndiriliyor (%…) → MP3'e çevriliyor → Hazır.
4. **ZIP indir** ile hepsi tek dosyada, ya da tek tek **MP3 indir**.

İndirilen dosyalar tarayıcının normal indirme klasörüne gider.

Ek özellikler:

- **İptal / Tekrar dene:** İndirme sürerken satırdaki "İptal" ile durdurabilir,
  başarısız satırı "Tekrar" ile yeniden kuyruğa alabilirsin.
- **Son dönüşümler:** Son 10 iş sayfanın altında listelenir; "Yeniden indir" ile
  aynı listeyi tek tıkla yeniden başlatabilirsin.
- **Tema:** Sağ üstteki düğme ile otomatik / açık / koyu arasında geçiş yap.
- **Telefondan aç:** "Telefondan aç" panelindeki QR kodu okutup aynı Wi-Fi'dan
  indirmeye devam edebilirsin.
- **Albüm düzeni:** Tek bir playlist yapıştırırsan ZIP içinde playlist adıyla
  klasör oluşur; ID3 albüm ve parça numarası da yazılır.

### Flash disk veya araba teybi için

- **ZIP'i aç**, içindeki MP3'leri flash diske kopyala. Araç üniteleri ZIP okuyamaz.
- Disk **FAT32** olmalı (eski üniteler exFAT/NTFS okumaz). Klasörü düz tut,
  aynı klasörde 1000'den az dosya bırak.
- Dosyalar `01 - Şarkı Adı.mp3`, `02 - ...` diye sıralanır; teyp bu sırayla çalar.
- Format zaten araç dostu: **MP3, 192 kbps sabit (CBR), 48 kHz stereo, ID3v2.3
  etiket**, `480×360` JPEG kapak gömülü.
- Dosya adlarındaki Türkçe harfler varsayılan olarak ASCII'ye çevrilir
  (`Şarkı → Sarki`); böylece eski ünitelerin ekranında bozuk karakter çıkmaz.
  Bilgisayarda Türkçe ad istiyorsan `.env` içinde `ASCII_FILENAMES=0` yap.

## 3. Ayarlar

Varsayılanlar `docker-compose.yml` içinde tanımlı. Değiştirmek için
`.env.example` dosyasını `.env` olarak kopyala ve düzenle:

| Ayar | Varsayılan | Açıklama |
|---|---|---|
| `HOST_PORT` | `8765` | Tarayıcıdaki port. Doluysa değiştir. |
| `BIND_ADDR` | `0.0.0.0` | `127.0.0.1` yaparsan sadece bu bilgisayardan erişilir. |
| `MP3_BITRATE` | `192K` | `128K`, `192K`, `256K`, `320K`. |
| `MAX_PARALLEL` | `2` | Aynı anda çevrilecek video sayısı. Yavaş PC'de `1`. |
| `MAX_URLS` | `50` | Tek seferde en fazla video. |
| `MAX_PLAYLIST_ITEMS` | `50` | Playlist'ten alınacak en fazla video. |
| `FILE_TTL_MINUTES` | `30` | İndirmeden sonra dosyanın yaşam süresi. |
| `MIN_FREE_MB` | `200` | Diskte bu kadar MB kalmazsa yeni indirme başlatılmaz. |
| `HISTORY_LIMIT` | `10` | "Son dönüşümler" kayıt sayısı (`0` = kapalı). |
| `NORMALIZE_AUDIO` | `0` | `1` = ses seviyesi normalizasyonu (ffmpeg loudnorm). |
| `LAN_IP` | — | Telefondan erişim/QR için bilgisayarın yerel IP'si (start betiği yazar). |
| `ASCII_FILENAMES` | `1` | `1` = dosya adları ASCII (`Sarki Adi.mp3`), `0` = Türkçe karakterler korunur. |
| `YTDLP_AUTO_UPDATE` | `0` | `1` ise her açılışta yt-dlp güncellenir. |

Değişiklikten sonra: `docker compose up -d`

## 4. Sorun giderme

**"Docker Desktop çalışmıyor" uyarısı**
Docker Desktop'ı başlat, simge yeşil olunca `start.bat`'ı tekrar çalıştır.

**Sayfa açılmıyor**
`docker compose logs --tail 50` çıktısına bak. Port doluysa `.env` içinde
`HOST_PORT=8766` gibi başka bir değer verip `docker compose up -d` çalıştır.

**"YouTube bot doğrulaması istedi" hatası**
YouTube, veri merkezi IP'lerinde bazen doğrulama ister. Sırayla:

1. `update.bat` çalıştır (yt-dlp güncellenir), sorun genelde buradan çözülür.
2. Çözülmezse tarayıcıda YouTube'a giriş yap ve bir "cookies.txt" dışa aktarma
   eklentisiyle (örn. *Get cookies.txt LOCALLY*) `youtube.com` çerezlerini indir.
   Dosyayı bu klasöre `cookies.txt` adıyla koy.
3. `docker-compose.yml` içindeki şu satırın başındaki `#` işaretini kaldır:
   ```yaml
   - ./cookies.txt:/cookies.txt:ro
   ```
4. `docker compose up -d --force-recreate`

> `cookies.txt` hesabına erişim demektir; kimseyle paylaşma, sürüm kontrolüne ekleme.

**"formats may be missing" uyarısı / bazı videolar inmıyor**
YouTube bazı videolarda JavaScript challenge çözücüsü istiyor. Ses indirmede
genelde gerekmez; gerekirse `.env` dosyasına `WITH_DENO=1` ekle ve imajı
yeniden derle:

```
docker compose build
docker compose up -d --force-recreate
```

Bu, imaja deno + yt-dlp-ejs ekler (imaj ~100 MB büyür).

**Belirli bir video inmiyor**
Özel, üyelere özel, yaş kısıtlı, canlı yayın veya kaldırılmış videolar
desteklenmez. Hata mesajı satırda yazar.

**Disk şişiyor**
`data` klasörünü istediğin zaman boşaltabilirsin; süresi dolan dosyalar
otomatik silinir. Container'ı durdurmak için: `docker compose down`

**Telefondan kullanmak**
Bilgisayar ve telefon aynı Wi-Fi'da olmalı. Bilgisayarın yerel IP'sini bul
(`ipconfig` → IPv4), telefondan `http://192.168.x.x:8765` aç. Windows ilk
seferde güvenlik duvarı sorarsa "Özel ağlar" için izin ver.

**Güvenlik notu:** Uygulamada şifre yok. Modemde port yönlendirme yapma,
`BIND_ADDR=0.0.0.0` bırakırsan sadece ev ağından erişilir.

## 5. Güncelleme

YouTube tarafında bir şey değiştiğinde (indirmeler bozulduğunda):

```
update.bat        (Windows)
./update.sh       (macOS / Linux)
```

Bu komut imajı sıfırdan kurar ve içindeki yt-dlp'yi günceller.

## 6. Kaldırma

```
docker compose down
docker image rm rasify:latest
```

Sonra bu klasörü silebilirsin.

---

## Teknik yapı

Her şey tek Docker imajının içinde çalışır; bilgisayarda Docker dışında hiçbir
şey kurulu olmak zorunda değil (Node, Python, ffmpeg, yt-dlp imajın içinde):

- **Backend:** Python 3.12 + FastAPI + uvicorn
- **Frontend:** aynı sürecin servis ettiği statik HTML/CSS/JS (build adımı yok)
- **Medya araçları:** ffmpeg (MP3 dönüşümü) + yt-dlp (indirme)

```
Dockerfile              python:3.12-alpine + ffmpeg + yt-dlp (~330 MB imaj)
docker-compose.yml      tek servis (proje adı: rasify), 8765 portu, ./data volume, healthcheck
app/main.py             FastAPI: job oluştur / durum / ZIP / tekil dosya / QR
app/worker.py           kuyruk (max 2 paralel) + yt-dlp süreç yönetimi
app/youtube.py          link ayıklama, playlist açma, hata çevirisi
app/naming.py           başlık temizleme + dosya adı normalizasyonu
app/history.py          son dönüşümler (history.json)
app/jobs.py             bellek içi iş kaydı + ZIP üretimi
app/static/             arayüz (framework yok, build yok; PWA manifest + SW)
tests/                  pytest: link ayıklama, adlandırma, ZIP, worker
scripts/set-lan-ip.ps1  start.bat için yerel IP tespiti
scripts/pick-port.ps1   boş port seçimi (8765 doluysa 8766...)
install/rasify-kur.bat  arkadaş için tek dosyalık kurulum
.github/workflows/      CI: test + imaj derleme
start.bat / update.bat  Windows başlatma / güncelleme
```

`docker compose ps` çıktısında servis `healthy` görünür; healthcheck her 30
saniyede `/api/health` adresini yoklar.

- İlerleme, yt-dlp'nin standart çıktısından okunur; arayüz 1 saniyede bir
  `/api/jobs/{id}` yoklar.
- ZIP, diskte ikinci kopya oluşturulmadan oluşturulur ve indirme bitince silinir.
- Dosyalar `/data/{jobId}` altında tutulur, `data/` klasörüne bağlanır.
- API: `POST /api/jobs`, `GET /api/jobs/{id}`, `GET /api/jobs/{id}/zip`,
  `GET /api/jobs/{id}/files/{itemId}`, `DELETE /api/jobs/{id}`,
  `POST /api/jobs/{id}/items/{itemId}/cancel`,
  `POST /api/jobs/{id}/items/{itemId}/retry`,
  `GET /api/history`, `POST /api/history/{id}/repeat`, `DELETE /api/history`,
  `GET /api/qr.svg`, `GET /api/health`.
- Testler: `docker build --target test -t rasify-test . && docker run --rm rasify-test`

## Yasal not

Bu araç kişisel kullanım için. İndirdiğin içeriğin telif haklarına ve
YouTube Hizmet Şartları'na uymak senin sorumluluğunda. İzinsiz dağıtım yapma.
