# Dokumentasi API AmbatuNourish v1

Base URL API:
- **Produksi (STB):** `https://stb.stei.fun/api/v1`
- **Lokal:** `http://localhost:8081/api/v1`

Dokumentasi interaktif tersedia di `/docs` (Swagger UI) dan spesifikasi mesin di `/openapi.json`. Pemeriksaan status server tersedia di `/health`.

---

## Ringkasannya dalam 1 Menit

1. **Daftar atau masuk** di `/auth/register` atau `/auth/login` untuk mendapatkan `token`.
2. Kirim `token` pada header setiap permintaan personal:
   ```http
   Authorization: Bearer <token>
   ```
3. Kirim `Content-Type: application/json` setiap kali mengirim body JSON.

Contoh cepat lewat `curl`:

```sh
# 1. Daftar akun baru
curl -sS -X POST https://stb.stei.fun/api/v1/auth/register \
  -H "Content-Type: application/json" \
  -d '{"name":"Rani","email":"rani@example.com","password":"Password123"}'

# 2. Scan barcode produk (ganti TOKEN dengan token dari langkah 1)
curl -sS https://stb.stei.fun/api/v1/products/barcode/3017620422003 \
  -H "Authorization: Bearer TOKEN"
```

---

## 1. Autentikasi, Profil, & Tautan AmbatuFit

Autentikasi **berdiri sendiri** di database server AmbatuNourish (`local_users` / `local_sessions`), sehingga daftar dan masuk tetap berjalan normal tanpa bergantung pada server mitra. Tautan ke akun **AmbatuFit** bersifat opsional.

| Endpoint | Body / Input | Respons | Keterangan |
| --- | --- | --- | --- |
| `GET /health` | — | `200 {status, service, apiVersion}` | Cek kesiapan API & SQLite |
| `POST /auth/register` | `{name, email, password}` | `201 Session` | Kata sandi minimal 6 karakter |
| `POST /auth/login` | `{email, password}` | `200 Session` | Mengembalikan `{token, user}` |
| `GET /auth/me` | — | `200 UserProfile` | Profil pengguna aktif |
| `PATCH /auth/me` | `{name}` | `200 UserProfile` | Ubah nama tampilan |
| `POST /auth/change-password` | `{currentPassword, newPassword}` | `200 {status, message}` | Sesi lama otomatis dicabut |
| `POST /auth/logout` | — | `204` | Mencabut sesi aktif |
| `GET /auth/ambatufit` | — | `200 {linked, email?, name?, linkedAt?}` | Status tautan akun AmbatuFit |
| `POST /auth/ambatufit/link` | `{email, password}` | `200 AmbatufitLinkStatus` | Menautkan akun AmbatuFit ke sesi ini |
| `DELETE /auth/ambatufit/link` | — | `200 {linked: false}` | Memutus tautan AmbatuFit |
| `POST /auth/reset-password` | `{email}` | `503 CONTRACT_PENDING` | Menunggu layanan email/recovery |

---

## 2. Katalog Produk & Perkiraan Generik

AmbatuNourish menggabungkan katalog lokal, pencarian ke Open Food Facts, perkiraan generik rata-rata/preset saat data kosong, dan produk buatan pengguna.

| Endpoint | Parameter / Body | Respons |
| --- | --- | --- |
| `GET /products/barcode/{barcode}` | Barcode numerik 4–24 digit (UPC-A / EAN-13) | `200 Product` |
| `GET /products` | Query: `q`, `source=ALL\|OPEN_FOOD_FACTS\|USER_ENTERED`, `discover=0\|1`, `page` | `200 Product[]` (maks. 30/halaman) |
| `GET /products/{id}` | ID produk | `200 Product` |
| `POST /products/{id}/refresh` | ID produk | `200 Product` (fallback cache `isStale: true` bila OFF gagal) |
| `GET /products/generic-presets` | — | `200 Preset[]` |
| `POST /products/generic-estimate` | `{query?, presetId?, productId?, barcode?}` | `201 Product` (`source: GENERIC_ESTIMATE`) |
| `GET /manual-products` | Query opsional `page` | `200 Product[]` |
| `POST /manual-products` | `ManualProductInput` | `201 Product` |
| `PUT /manual-products/{id}` | `ManualProductInput` | `200 Product` |
| `DELETE /manual-products/{id}` | — | `204` |

**Aturan penting model gizi (`NutrientFacts`):**
- Satuan kanonik per `100 g` (`basis: "MASS"`) atau per `100 ml` (`basis: "VOLUME"`).
- Nilai `null` berarti **tidak diketahui**, sedangkan `0` berarti **nol eksplisit**.
- Satuan per nutrien: `energy` dalam `kkal`, `sodium` dalam `mg`, sedangkan `protein`, `carbohydrate`, `fat`, `sugar`, `transFat`, dan `fiber` dalam `g`.

Contoh `POST /manual-products`:

```json
{
  "name": "Oat Instan",
  "brand": "Contoh",
  "basis": "MASS",
  "serving": { "quantity": 35, "unit": "g" },
  "nutrientsPer100": { "energy": 370, "protein": 12, "sugar": 1, "sodium": 5 }
}
```

---

## 3. Preferensi & Penilaian Gizi

| Endpoint | Body | Respons |
| --- | --- | --- |
| `GET /preferences` | — | `200 Preference[]` (`sugar`, `sodium`, `ingredients`) |
| `PUT /preferences/{id}` | `{value: number\|null}` atau `{ingredients: string[]}` | `200 Preference` |
| `DELETE /preferences/{id}` | — | `204` |
| `POST /assessment/product` | `{productId, portion: {quantity, unit}}` | `200 ProductAssessment` |
| `POST /assessment/meal` | `{items: MealItem[]}` | `200 MealAssessment` |
| `POST /assessment/compare` | `{productIds: string[], portion?}` (maks. 3 produk) | `200 ComparisonColumn[]` |

Hasil penilaian (`outcome`) bernilai salah satu dari `COCOK`, `KURANG_COCOK`, atau `BELUM_DAPAT_DINILAI` disertai daftar bukti per aturan pada array `evidence`.

---

## 4. Favorit, Jadwal Makan, Ringkasan, & Sinkronisasi Offline

| Endpoint | Input / Query | Respons |
| --- | --- | --- |
| `GET /favorites` | Query opsional `page` | `200 Favorite[]` (maks. 50/halaman) |
| `POST /favorites` | `{name, items, slotHint?, note?}` | `201 Favorite` |
| `GET /favorites/{id}` / `PUT` / `DELETE` | ID favorit | `200 Favorite` / `204` |
| `GET /meal-plans` | Query opsional `from`, `to` (`YYYY-MM-DD`) | `200 MealPlan[]` |
| `GET /consumption/daily-summary` | Query wajib `date=YYYY-MM-DD` & `timezone=Asia/Jakarta` | `200 DailySummary` |
| `GET /consumption/daily-targets` | — | `200 {}` atau target AmbatuFit |
| `GET /sync` | — | `200 {plans, records}` |
| `POST /sync` | `{operations: SyncOperation[]}` (1–50 operasi) | `200 SyncResult[]` |

**Cara kerja `POST /sync`:**
- `entityType`: `MEAL_PLAN` atau `CONSUMPTION`.
- `op`: `CREATE`, `UPDATE`, atau `DELETE` (`payload: null` untuk `DELETE`).
- Gunakan `opId` yang sama saat mencoba ulang request jaringan agar tetap **idempoten** (server mengembalikan hasil sebelumnya tanpa duplikasi).
- Setiap hasil per operasi berbentuk `ACCEPTED`, `CONFLICT` (menyertakan `server` dan `deleted`), `REJECTED`, atau `RETRYABLE`.

---

## 5. Integrasi Mitra (AmbatuFit & AmbatuEat)

### AmbatuFit *(aktif jika akun ditautkan di `/auth/ambatufit/link`)*
- `GET /nutrition-plan`: mengambil plan berstatus `active` milik pengguna (`null` jika belum menautkan akun atau belum ada plan aktif).
- `GET /nutrition-plan/booking-offer`: mengembalikan daftar ahli gizi jika `safety_level` plan bernilai `review_recommended` atau `urgent`.
- `GET /nutrition-plan/conflicts`: memeriksa perbedaan aturan plan vs preferensi.
- Sinkronisasi catatan konsumsi `CREATE` otomatis dikirim ke `/monitoring/entries` AmbatuFit melalui antrean outbox internal.

### AmbatuEat *(menggunakan API key server)*
- `GET /regional-foods` (query opsional `q`) & `GET /regional-foods/{id}`: daftar dan detail makanan daerah beserta varian porsi.
- `GET /walking-trails` (query `area`, `limit`) & `GET /walking-trails/{id}`: rute jalur kuliner beserta koordinat titik singgah dan `foodIds`.
- `POST /restaurants/search` (`{planId, location: {kind: "GPS"|"MANUAL", ...}}`) & `GET /restaurants/locations` (query `q`): rekomendasi titik kuliner terdekat dari rencana makan.

---

## 6. Rute Mitra Server-to-Server

Diakses oleh backend mitra memakai header `X-API-Key` (jalur publik `/api/v1/partner/...`):
- `GET /partner/products/barcode/{barcode}` → `200 Product`
- `POST /partner/assessment/product` dengan `{barcode, portion, preferences?}` → `200 ProductAssessment`

---

## 7. Format Error & Batasan

Semua error JSON memakai format seragam:

```json
{
  "status": 422,
  "code": "VALIDATION",
  "message": "Pesan ringkas error.",
  "data": {
    "email": { "message": "Masukkan alamat email yang valid." }
  }
}
```

| Status | Arti | Kode Umum |
| --- | --- | --- |
| `401` | Token tidak ada / kedaluwarsa atau API key salah | `UNAUTHORIZED` |
| `404` | Data tidak ditemukan dalam cakupan pengguna | `NOT_FOUND` |
| `413` / `415` | Payload > 1 MiB atau bukan `application/json` | `BODY_TOO_LARGE` / `CONTENT_TYPE` |
| `422` | Validasi field gagal | `VALIDATION` |
| `429` | Rate limit lokal auth/mitra terlampaui | `RATE_LIMITED` |
| `502` / `503` / `504` | Layanan eksternal bermasalah atau batas waktu habis | `PARTNER_UNAVAILABLE`, `OFF_TIMEOUT`, `CONTRACT_PENDING` |

Semua respons core menyertakan header `X-Request-ID` untuk penelusuran log.
