# Changelog

## 1.1.0 — 2026-12-13

### Eklendi

- Satır bazında **iptal** ve **tekrar dene**.
- **Son dönüşümler** geçmişi (son 10 iş) ve tek tıkla yeniden indirme.
- **Tema seçici**: otomatik / açık / koyu.
- **QR kodu** ile telefondan erişim paneli (LAN IP otomatik algılanır).
- Playlist adı → ZIP içinde klasör + ID3 albüm (`TALB`) ve parça numarası (`TRCK`).
- Başlık temizleme: `(Official Video)`, `[4K]`, `(Lyrics)` gibi ekler ayıklanır.
- Opsiyonel **ses normalizasyonu** (`NORMALIZE_AUDIO=1`, ffmpeg loudnorm).
- **PWA** manifest + service worker (ana ekrana eklenebilir).
- **pytest** test paketi (41 test: link ayıklama, adlandırma, ZIP, worker).
- GitHub Actions: test + imaj derleme.

### Düzeltildi

- İş silinince çalışan `yt-dlp` süreci artık gerçekten durduruluyor.
- TTL süpürücüsü, devam eden indirmelerin klasörünü silmiyor.
- Latin dışı başlıklar (Kiril, Arapça, emoji) artık `ses.mp3` olmuyor.
- Diskte yeterli yer yoksa anlaşılır hata veriliyor.
- Arayüzdeki limitler (video sayısı, playlist limiti) `/api/health`'ten geliyor.
- MP3/ZIP indirmelerinde `HEAD` desteği (indirme yöneticileri için).

### Değişti

- Kapak resmi PNG yerine **JPEG** olarak gömülüyor (daha küçük, daha uyumlu).
- Tekil MP3 indirmelerinde dosya adı sıra önekiyle geliyor (`01 - Sarki.mp3`).
- Proje adı **rasify**; imaj ve container `rasify`.

## 1.0.0 — 2026-12-13

- İlk sürüm: toplu YouTube → MP3, ZIP indirme, 192 kbps CBR, ID3v2.3 + kapak,
  canlı ilerleme, 30 dakika TTL, Docker tek container, Türkçe arayüz.
