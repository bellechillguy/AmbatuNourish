# AmbatuNourish

Aplikasi mobile Expo untuk katalog produk pangan, penilaian gizi sesuai preferensi pengguna, jadwal makan, dan catatan konsumsi harian. Backend ditulis dengan Python dan SQLite di `backend/nourish`, dijalankan di belakang Nginx. Dokumentasi endpoint ada di [backend/API.md](backend/API.md).

## Menjalankan secara lokal

Siapkan Docker Compose, Node.js 24 LTS (24.3 atau lebih baru), dan Expo Go (SDK 58) jika ingin mencoba di ponsel.

### 1. Siapkan environment dan dependensi

Jalankan dari folder utama `AmbatuNourish`:

```sh
test -f .env || cp .env.example .env
test -f frontend/.env || cp frontend/.env.example frontend/.env
npm --prefix frontend install
```

Jika memakai Expo Go di HP (satu jaringan Wi-Fi dengan laptop), isi `frontend/.env` dengan IP LAN laptop:

```dotenv
EXPO_PUBLIC_API_URL=http://192.168.1.2:8081/api/v1
EXPO_PUBLIC_USE_MOCK=false
```

Untuk simulator iOS atau emulator Android, kosongkan `EXPO_PUBLIC_API_URL` agar aplikasi otomatis memakai alamat lokal platform.

### 2. Jalankan backend (port 8081)

Autentikasi (`Buat akun`, `Masuk`, profil, ubah kata sandi) berjalan mandiri di SQLite server (`nourish.sqlite3`), sehingga aplikasi dapat dipakai penuh tanpa bergantung pada server mitra:

```sh
NOURISH_BIND_ADDRESS=0.0.0.0 docker compose up -d --wait
curl -fsS http://127.0.0.1:8081/api/health
```

Tambahkan `--build` setelah `up -d` setiap kali mengubah kode backend (atau tambahkan `-f docker-compose.dev.yml` bila ingin volume SQLite dev terpisah). Untuk menjalankan langsung tanpa Docker (butuh Python 3.12):

```sh
cd backend
python3 -m nourish
```

Anda juga bisa mencoba endpoint katalog dan penilaian memakai [backend/api.http](backend/api.http), atau memakai akun demo lokal di [frontend/README.md](frontend/README.md#akun-demo).

### 3. Jalankan frontend (port 8082)

```sh
npm --prefix frontend start
```

Scan QR Metro lewat Expo Go (Android) atau Kamera (iPhone). Mulai ulang Metro setiap kali mengubah `frontend/.env`.

## Integrasi layanan mitra

AmbatuNourish terhubung ke dua layanan mitra melalui service `integration`:

- **AmbatuFit** (`https://ambatufit.stei.fun/api/v1`): menarik Nutrition Plan aktif (target kalori/makro harian), rekomendasi konsultasi ahli gizi, slot jadwal, dan booking konsultasi menggunakan `AMBATUFIT_API_KEY` (`X-API-Key`) tanpa mewajibkan login user. Penautan akun di menu **Profil → Akun AmbatuFit** bersifat opsional untuk memakai plan pribadi dan menyinkronkan catatan konsumsi ke `/monitoring/entries`.
- **AmbatuEat** (`https://pawpaw.stei.fun/api/v1`): daftar dan detail makanan daerah, jalur kuliner beserta koordinat titik singgah, serta pencarian lokasi terdekat.

API key mitra (AmbatuFit dan AmbatuEat) serta secret internal hanya disimpan di server dan tidak pernah dikirim ke bundle mobile. Rute yang belum memiliki kontrak di sisi mitra, seperti lupa kata sandi tanpa login (`POST /auth/reset-password`), mengembalikan `503 CONTRACT_PENDING`.

Untuk membaca katalog Open Food Facts atau menilai produk dari layanan lain ke AmbatuNourish (`/api/v1/partner`), isi `NOURISH_PARTNER_API_KEY` di `.env` server.

### Menjalankan service integrasi

Isi variabel berikut di `.env`:

```dotenv
NOURISH_INTEGRATION_API_KEY=<secret-acak>
AMBATUFIT_BASE_URL=https://ambatufit.stei.fun/api/v1
AMBATUFIT_API_KEY=<api-key-ambatufit>
AMBATUEAT_BASE_URL=https://pawpaw.stei.fun/api/v1
AMBATUEAT_API_KEY=<api-key-ambatueat>
```

Ada dua cara menghubungkan `core` dengan `integration`:

1. Satu host (misalnya langsung di STB): tambahkan `COMPOSE_FILE=docker-compose.yml:docker-compose.integration.yml` dan `NOURISH_INTEGRATION_BASE_URL=http://integration:8080` di `.env`, lalu jalankan `docker compose up -d --build --wait`.
2. Host terpisah: jalankan `docker compose -f docker-compose.integration.yml up -d --build --wait` di host integrasi, arahkan proxy HTTPS ke `http://127.0.0.1:8090`, lalu isi `NOURISH_INTEGRATION_BASE_URL` di `.env` STB dengan alamat HTTPS tersebut.

Referensi kontrak mitra tersedia di [OpenAPI AmbatuFit](https://ambatufit.stei.fun/openapi.json) dan [repositori AmbatuEat](https://github.com/mimumscar/AmbatuEat).

## Deployment di STB

Server publik memakai `stb.stei.fun` lewat Cloudflare Tunnel yang meneruskan traffic ke gateway Nginx di port `80` loopback (`[::1]:80`).

| Endpoint | URL |
| --- | --- |
| Base API | `https://stb.stei.fun/api/v1` |
| Swagger UI | `https://stb.stei.fun/docs` |
| OpenAPI JSON | `https://stb.stei.fun/openapi.json` |
| Health check | `https://stb.stei.fun/health` |

Untuk mengarahkan aplikasi Expo ke server STB, isi `frontend/.env` dengan `EXPO_PUBLIC_API_URL=https://stb.stei.fun/api/v1` dan `EXPO_PUBLIC_USE_MOCK=false`.

### Setup server baru

Clone branch `main`, siapkan `.env` (`NOURISH_BIND_ADDRESS=[::1]`, `NOURISH_GATEWAY_PORT=80`, `OFF_USER_AGENT`, dan variabel integrasi), lalu jalankan Compose:

```sh
mkdir -p /www/apps
cd /www/apps
git clone --branch main --single-branch https://github.com/bellechillguy/AmbatuNourish.git ambatunourish
cd ambatunourish
umask 077 && cp .env.example .env
docker compose up -d --build --wait
```

Di Cloudflare Tunnel, buat aturan **Published application** untuk hostname `stb.stei.fun` dengan service `http://localhost:80` dan path `^/(api(/.*)?|health|docs/?|openapi[.]json)$`, di atas rule aaPanel (port `1122`). Lihat [routing Cloudflare Tunnel](https://developers.cloudflare.com/tunnel/concepts/routing/). Di STB yang sudah berjalan, `ambatunourish-deploy.timer` mengecek pembaruan branch `main` setiap dua menit (log ada di `journalctl -u ambatunourish-deploy.service -f`).

```sh
docker compose up -d --build --wait core gateway
docker compose ps
curl -gfsS 'http://[::1]/health'
curl -fsS https://stb.stei.fun/health
```

Untuk host tanpa timer, jalankan `git pull --ff-only origin main` dari folder repo lalu ulangi perintah Compose.

| Hasil deployment | URL |
| --- | --- |
| Base URL | `https://stb.stei.fun/api/v1` |
| Swagger UI | `https://stb.stei.fun/docs` |
| Spesifikasi OpenAPI | `https://stb.stei.fun/openapi.json` |
| Health check | `https://stb.stei.fun/health` |
| Repo dan dokumentasi | [AmbatuNourish](https://github.com/bellechillguy/AmbatuNourish) |

Untuk membuka API publik dari Expo, gunakan `EXPO_PUBLIC_API_URL=https://stb.stei.fun/api/v1` di `frontend/.env` dan mulai ulang Metro. `/api` lama tetap bisa dipakai klien yang sudah terpasang. Login dengan akun AmbatuFit memerlukan konfigurasi pada bagian [Integrasi layanan mitra](#integrasi-layanan-mitra). Pengujian akun lokal memakai override development dan volume sendiri.

Migration SQL pada `backend/nourish/migrations` berjalan berurutan dan atomik saat startup. Sebelum upgrade, buat cadangan dengan SQLite online backup. Uji pemulihan pada volume staging. Untuk rollback skema, hentikan backend, pulihkan cadangan lengkap sebelum upgrade ke volume terpisah, lalu gunakan image versi yang sesuai.

```sh
docker compose exec core python -c 'import sqlite3; a=sqlite3.connect("/data/nourish.sqlite3"); b=sqlite3.connect("/tmp/nourish-backup.sqlite3"); a.backup(b); b.close(); a.close()'
docker compose cp core:/tmp/nourish-backup.sqlite3 ./nourish-backup.sqlite3
```

## Build APK Android (EAS Build)

Konfigurasi build Android tersedia di [frontend/eas.json](frontend/eas.json). Profil `preview` dan `production` menghasilkan berkas `.apk` yang sudah diarahkan ke `https://stb.stei.fun/api/v1` (`EXPO_PUBLIC_USE_MOCK=false`).

```sh
cd frontend
npx eas-cli login
npx eas-cli build -p android --profile preview
```

- **Halaman build EAS:** [EAS Build (preview APK)](https://expo.dev/accounts/bellechillguys-team/projects/ambatunourish/builds/a2fce454-582f-410a-bb92-f23db26b0182)
- **Unduhan APK (Google Drive):** [AmbatuNourish-preview.apk](https://drive.google.com/file/d/1FmhmM5Tn2dM9TZhxHFEjekmV--FOLR7F/view?usp=sharing)

## Pengujian

```sh
PYTHONPATH=backend python3 -m unittest discover -s backend/tests -v
cd frontend
npm run typecheck
npm test -- --runInBand
npx expo-doctor
```
