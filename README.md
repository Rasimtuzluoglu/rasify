# rasify

YouTube linklerini topluca MP3'e çeviren, kendi makinenizde Docker ile çalışan hafif bir web uygulaması. Linkleri yapıştırın, dönüştürün, tek ZIP olarak indirin.

![Docker](https://img.shields.io/badge/Docker-ready-2496ED?logo=docker&logoColor=white)
![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![License](https://img.shields.io/badge/license-MIT-1c1a16)

![rasify — açık tema](docs/screenshot-light.png)

![rasify — koyu tema](docs/screenshot-dark.png)

## Özellikler

- **Toplu işleme:** alt alta, yan yana, virgülle veya bir metnin içinden link ayıklama; playlist ve Shorts desteği (en fazla 50 video).
- **Tutarlı çıktı:** 192 kbps CBR MP3, 48 kHz stereo, ID3v2.3 etiketler, JPEG kapak.
- **Playlist düzeni:** ZIP içinde playlist adıyla klasör, ID3 albüm ve parça numarası.
- **Araç / flash uyumlu:** ASCII dosya adları (`Sarki Adi.mp3`), `01 - ...` sıra öneki, JPEG kapak.
- **Kontrol:** satır bazında iptal ve tekrar dene, genel ilerleme, iki paralel indirme kuyruğu.
- **Geçmiş:** son 10 dönüşüm, tek tıkla yeniden indirme.
- **Arayüz:** kâğıt-mürekkep teması, açık/koyu mod, mobil öncelikli, PWA olarak kurulabilir.
- **Telefondan erişim:** yerel ağ adresi için QR kodu.
- **Temizlik:** dosyalar indirildikten 30 dakika sonra silinir, disk dolmadan uyarı verir.

## Hızlı başlangıç

```bash
git clone https://github.com/Rasimtuzluoglu/rasify.git
cd rasify
docker compose up -d --build
```

Ardından http://localhost:8765 adresini açın. Gereksinim: Docker (Compose v2). Python, Node veya ffmpeg kurmanız gerekmez; hepsi imajın içindedir.

**Windows tek dosyalık kurulum:** `install/rasify-kur.bat` — Docker Desktop kuruluysa çift tıklamak yeterlidir. Uygulamayı `%USERPROFILE%\rasify` altına kurar, masaüstüne kısayol ekler ve başlatır. Docker yoksa indirme sayfasını açar.

**Çevrimdışı kurulum:** `docker save rasify:latest -o rasify-image.tar` ile imajı dışa aktarıp `.bat` dosyasının yanına koyun; betik derleme yapmadan yükler.

## Yapılandırma

Ayarlar `.env` dosyasından okunur (`.env.example` dosyasını kopyalayın). Değişiklik sonrası `docker compose up -d`.

| Değişken | Varsayılan | Açıklama |
|---|---|---|
| `HOST_PORT` | `8765` | Tarayıcı portu. Doluysa `start` betiği boş port seçer. |
| `BIND_ADDR` | `0.0.0.0` | Yalnızca yerel erişim için `127.0.0.1`. |
| `MP3_BITRATE` | `192K` | `128K`, `192K`, `256K`, `320K`. |
| `MAX_PARALLEL` | `2` | Eşzamanlı indirme sayısı. |
| `MAX_URLS` | `50` | İş başına en fazla video. |
| `MAX_PLAYLIST_ITEMS` | `50` | Playlist'ten alınacak en fazla video. |
| `FILE_TTL_MINUTES` | `30` | Dosyaların indirme sonrası yaşam süresi. |
| `MIN_FREE_MB` | `200` | Bu değerin altında yeni indirme başlatılmaz. |
| `HISTORY_LIMIT` | `10` | Geçmiş kayıt sayısı (`0` = kapalı). |
| `NORMALIZE_AUDIO` | `0` | `1` = ffmpeg `loudnorm` (tepe −1.5 dB). |
| `ASCII_FILENAMES` | `1` | `1` = ASCII dosya adları, `0` = Unicode korunur. |
| `LAN_IP` | — | QR / telefondan erişim için yerel IP. |
| `COOKIES_FILE` | — | `cookies.txt` yolu (bot doğrulaması için). |
| `YTDLP_AUTO_UPDATE` | `0` | Açılışta yt-dlp güncelle. |
| `WITH_DENO` | `0` | Build arg: JS challenge çözücüsü (deno + yt-dlp-ejs). |

## Kullanım

1. Linkleri yapıştırın (satır, virgül veya serbest metin fark etmez).
2. **Dönüştür** — her satırda canlı durum ve yüzde görünür.
3. **ZIP indir** veya satır bazında **MP3 indir**.

Kısayollar: `Ctrl/Cmd + Enter` ile gönderim. İndirme sürerken **İptal**, hatalı satırda **Tekrar** kullanılabilir. "Son dönüşümler" bölümünden önceki listeler yeniden başlatılabilir.

## API

| Metot | Yol | Açıklama |
|---|---|---|
| `POST` | `/api/jobs` | Link listesinden iş oluşturur. |
| `GET` | `/api/jobs/{id}` | Durum, yüzdeler, indirme bağlantıları. |
| `GET` | `/api/jobs/{id}/zip` | Hazır MP3'leri ZIP olarak indirir. |
| `GET` | `/api/jobs/{id}/files/{itemId}` | Tek MP3 indirir. |
| `DELETE` | `/api/jobs/{id}` | İşi iptal eder ve dosyaları siler. |
| `POST` | `/api/jobs/{id}/items/{itemId}/cancel` | Tek satırı iptal eder. |
| `POST` | `/api/jobs/{id}/items/{itemId}/retry` | Hatalı satırı yeniden kuyruğa alır. |
| `GET` | `/api/history` | Son dönüşümler. |
| `POST` | `/api/history/{id}/repeat` | Geçmiş kaydını yeniden çalıştırır. |
| `DELETE` | `/api/history` | Geçmişi temizler. |
| `GET` | `/api/qr.svg?url=` | QR kodu (SVG). |
| `GET` | `/api/health` | Sürüm, limitler, boş disk, LAN adresi. |

## Mimari

Tek container: FastAPI backend, statik frontend ve medya araçları aynı imajda (~330 MB).

- **Backend:** Python 3.12, FastAPI, uvicorn.
- **İşleyici:** `yt-dlp` alt süreçleri, `asyncio` kuyruğu, iş başına 2 paralel indirme.
- **Medya:** ffmpeg (MP3 dönüşümü, kapak, `loudnorm`), mutagen (ID3).
- **Frontend:** bağımlılıksız HTML/CSS/JS, build adımı yok.
- **Durum:** işler bellekte, dosyalar `data/` altında; TTL süpürücüsü ve disk koruması.

```
app/main.py        FastAPI rotaları
app/worker.py      kuyruk, yt-dlp süreçleri, iptal, TTL
app/youtube.py     link ayıklama, playlist açma, hata eşleme
app/naming.py      başlık temizleme, ASCII adlandırma
app/history.py     son dönüşümler
app/static/        arayüz + PWA
tests/             pytest
install/           Windows kurulum betiği
```

## Geliştirme

```bash
# testler
docker build --target test -t rasify-test .
docker run --rm rasify-test

# çalışan imaj
docker build -t rasify:ci .
```

CI (GitHub Actions) her push'ta testleri çalıştırır ve imajı derler.

## Sorun giderme

- **"Bot doğrulaması" hatası:** `update.bat`/`update.sh` ile yt-dlp'yi güncelleyin; sürerse `cookies.txt` ekleyip `COOKIES_FILE` ile bağlayın.
- **"formats may be missing":** `.env` içine `WITH_DENO=1` yazıp imajı yeniden derleyin.
- **Port dolu:** `start` betiği boş port seçer; `.env` içindeki `HOST_PORT` ile sabitleyebilirsiniz.
- **Dosyalar birikiyor:** `data/` klasörünü boşaltın; süresi dolan dosyalar otomatik silinir.

## Lisans

MIT © [Rasim Tuzluoğlu](https://github.com/Rasimtuzluoglu)

Bu araç kişisel kullanım içindir. İndirilen içeriğe ilişkin telif ve platform koşullarına uymak kullanıcının sorumluluğundadır.
