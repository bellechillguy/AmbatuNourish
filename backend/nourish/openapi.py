from .api_schemas import BARCODE, DATE, EMAIL, ID_SCHEMA, SCHEMAS, STRING, enum, fields, many, ref


API_BASE = '/api/v1'
DISCOVERY = {
    'service': 'ambatunourish', 'apiVersion': '1', 'baseUrl': API_BASE,
    'docs': '/docs', 'openapi': '/openapi.json', 'health': '/health',
}

SWAGGER_HTML = b'''<!doctype html>
<html lang="id">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>AmbatuNourish API Docs</title>
  <link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/swagger-ui-dist@5.34.1/swagger-ui.css"
        integrity="sha384-4c3vsE5f+trhFyHrFrLM1fFGUn531NIaC7dcqEWIJdoRQJ5CkJbSuSCwXLpaS1KF" crossorigin="anonymous">
  <style>
    body { margin: 0; background: #F6F5F0; color: #14221A; font-family: system-ui, -apple-system, sans-serif; }
    .swagger-ui .topbar { background: #1B5E3F; padding: 10px 0; }
    .swagger-ui .topbar .download-url-wrapper { display: none; }
    .swagger-ui .info { margin: 28px 0 20px; }
    .swagger-ui .info .title { color: #14221A; font-weight: 700; }
    .swagger-ui .info .description p,
    .swagger-ui .info .description li { font-size: 14px; line-height: 1.6; color: #2F3D34; }
    .swagger-ui .info .description h3 { margin-top: 18px; color: #1B5E3F; font-size: 15px; }
    .swagger-ui .opblock-tag { border-bottom: 1px solid #E2E0D6; font-size: 17px; color: #14221A; }
    .swagger-ui .opblock { border-radius: 10px; box-shadow: none; }
    .swagger-ui .scheme-container { background: #FFFFFF; box-shadow: none; border-top: 1px solid #E2E0D6; border-bottom: 1px solid #E2E0D6; }
    .swagger-ui .wrapper { max-width: 1120px; }
  </style>
</head>
<body>
  <div id="swagger-ui"></div>
  <noscript><a href="/openapi.json">Buka spesifikasi OpenAPI AmbatuNourish</a></noscript>
  <script src="https://cdn.jsdelivr.net/npm/swagger-ui-dist@5.34.1/swagger-ui-bundle.js"
          integrity="sha384-XFYN47VzPiDY6qPtxYKg0nqUeW/upo20xf1j2SUE7gT/i35FJB4cuS/71Iegzk8Z" crossorigin="anonymous"></script>
  <script>
    SwaggerUIBundle({
      url: '/openapi.json',
      dom_id: '#swagger-ui',
      deepLinking: true,
      docExpansion: 'list',
      defaultModelsExpandDepth: 1,
      displayRequestDuration: true,
      filter: true,
      persistAuthorization: true,
      validatorUrl: null
    });
  </script>
</body>
</html>'''


def public_path(path):
    if path.startswith('/partner/v1/'):
        return path.replace('/partner/v1/', '/partner/', 1)
    return path


def parameter(name, schema, *, location='query', required=False, description=None):
    value = {'name': name, 'in': location, 'required': required, 'schema': schema}
    if description:
        value['description'] = description
    return value


PAGE = parameter('page', {'type': 'integer', 'minimum': 1, 'maximum': 100_000, 'default': 1})
Q = parameter('q', {'type': 'string', 'maxLength': 120})
PRODUCTS = many(ref('Product'))
FAVORITES = many(ref('Favorite'))
ITEMS = fields({'items': many(ref('MealItem'), minItems=1, maxItems=30)}, 'items')
PLAN_PENDING = 'Kontrak Ambatufit masih ditunggu.'
IDENTITY_LOCAL = 'Autentikasi mandiri AmbatuNourish menggunakan penyimpanan lokal server.'
FIT_LINK = 'Menghubungkan akun AmbatuFit opsional untuk target Nutrition Plan, penawaran konsultasi, dan sinkronisasi monitoring.'
RESTAURANT_PENDING = 'Kontrak lokasi dan menu Ambatueat masih ditunggu.'
CATALOG_ERRORS = (404, 429, 502, 503, 504)
PARTNER_ERRORS = (429, 502, 503, 504)
AMBATUFIT_LINK = fields({'linked': {'type': 'boolean'}, 'email': EMAIL, 'name': STRING, 'linkedAt': STRING}, 'linked')
REGIONAL_SUMMARY_FIELDS = {'id': ID_SCHEMA, 'name': STRING, 'region': STRING}
REGIONAL_SUMMARY = fields(REGIONAL_SUMMARY_FIELDS, *REGIONAL_SUMMARY_FIELDS)
REGIONAL_VARIANT_FIELDS = {
    'id': STRING, 'name': STRING, 'portionQuantity': {'type': 'number', 'exclusiveMinimum': 0},
    'portionUnit': STRING, 'source': STRING,
    'nutrition': {'type': ['object', 'null'], 'additionalProperties': {'type': 'number', 'minimum': 0}},
}
REGIONAL_FIELDS = {
    **REGIONAL_SUMMARY_FIELDS, 'story': STRING,
    'variants': many(fields(REGIONAL_VARIANT_FIELDS, *REGIONAL_VARIANT_FIELDS), minItems=1, maxItems=20),
}
TRAIL_STOP_FIELDS = {
    'id': STRING, 'placeName': STRING,
    'latitude': {'type': 'number', 'minimum': -90, 'maximum': 90},
    'longitude': {'type': 'number', 'minimum': -180, 'maximum': 180},
    'foodIds': many(ID_SCHEMA, maxItems=20),
}
TRAIL_FIELDS = {
    'id': ID_SCHEMA, 'title': STRING, 'area': STRING,
    'distanceM': {'type': 'integer', 'minimum': 1, 'maximum': 100000},
    'stops': many(fields(TRAIL_STOP_FIELDS, *TRAIL_STOP_FIELDS), minItems=2, maxItems=30),
}
TRAIL = fields(TRAIL_FIELDS, *TRAIL_FIELDS)
JSON = 'application/json'
ERROR_MESSAGES = {
    401: 'Bearer token atau API key diperlukan dan harus valid.',
    404: 'Data tidak ditemukan dalam cakupan pemanggil.',
    405: 'Metode HTTP tidak tersedia.',
    413: 'Ukuran permintaan melebihi 1 MiB.',
    415: 'Body harus menggunakan application/json.',
    422: 'Nilai permintaan tidak valid.',
    429: 'Batas permintaan terlampaui.',
    502: 'Layanan eksternal tidak tersedia atau mengembalikan data tidak valid.',
    503: 'Integrasi mitra belum tersedia atau layanan eksternal membatasi permintaan.',
    504: 'Permintaan ke layanan eksternal melewati batas waktu.',
}


def json_body(schema, example=None):
    content = {'schema': schema}
    if example is not None:
        content['example'] = example
    return {JSON: content}


def error_response(status):
    response = {'description': ERROR_MESSAGES[status], 'content': json_body(ref('Error'))}
    if status in (413, 429):
        response['content']['text/html'] = {'schema': STRING}
    return response


def operation(summary, schema=None, *, status=200, body=None, example=None, query=(), errors=(), description=None):
    responses = {str(status): {'description': 'Berhasil' if status != 204 else 'Berhasil tanpa body.'}}
    if schema is not None:
        responses[str(status)]['content'] = json_body(schema)
    responses.update({str(code): error_response(code) for code in errors})
    spec = {'summary': summary, 'responses': responses}
    if query:
        spec['parameters'] = list(query)
    if body is not None:
        spec['requestBody'] = {'required': True, 'content': json_body(body, example)}
    if description:
        spec['description'] = description
    return spec


OPERATIONS = {
    ('GET', '/health'): operation('Periksa kesiapan API dan SQLite', ref('Health')),
    ('POST', '/auth/register'): operation('Buat akun AmbatuNourish', ref('Session'), status=201, body=ref('Register'),
                                         example={'name': 'Rani Pratiwi', 'email': 'rani@example.com', 'password': 'Password123'},
                                         description=IDENTITY_LOCAL),
    ('POST', '/auth/login'): operation('Masuk ke AmbatuNourish', ref('Session'), body=ref('Login'),
                                      example={'email': 'rani@example.com', 'password': 'Password123'},
                                      errors=(401,), description=IDENTITY_LOCAL),
    ('POST', '/auth/reset-password'): operation('Minta reset kata sandi', body=fields({'email': EMAIL}, 'email'),
                                               example={'email': 'rani@example.com'},
                                               status=503, errors=(429, 503), description=PLAN_PENDING),
    ('POST', '/auth/change-password'): operation('Ubah kata sandi akun aktif',
        fields({'status': STRING, 'message': STRING}, 'status', 'message'),
        body=fields({'currentPassword': STRING, 'newPassword': STRING}, 'currentPassword', 'newPassword'),
        example={'currentPassword': 'Password123', 'newPassword': 'PasswordBaru456'},
        errors=(422,), description=IDENTITY_LOCAL),
    ('POST', '/auth/logout'): operation('Akhiri sesi AmbatuNourish', status=204, description=IDENTITY_LOCAL),
    ('GET', '/auth/me'): operation('Ambil profil pengguna', ref('Profile'), description=IDENTITY_LOCAL),
    ('PATCH', '/auth/me'): operation('Ubah nama pengguna', ref('Profile'), body=fields({'name': STRING}, 'name'),
                                     example={'name': 'Rani Sari'}),
    ('GET', '/auth/ambatufit'): operation('Status tautan akun AmbatuFit', AMBATUFIT_LINK, description=FIT_LINK),
    ('POST', '/auth/ambatufit/link'): operation('Hubungkan akun AmbatuFit', AMBATUFIT_LINK, body=ref('Login'),
                                                example={'email': 'rani.fit@example.com', 'password': 'FitPassword123'},
                                                errors=(422, *PARTNER_ERRORS), description=FIT_LINK),
    ('DELETE', '/auth/ambatufit/link'): operation('Putuskan tautan akun AmbatuFit', AMBATUFIT_LINK,
                                                  errors=PARTNER_ERRORS, description=FIT_LINK),
    ('GET', '/products'): operation('Cari produk pangan', PRODUCTS, query=(
        Q, PAGE, parameter('source', enum('ALL', 'OPEN_FOOD_FACTS', 'USER_ENTERED'), description='Filter sumber produk.'),
        parameter('discover', enum('0', '1'), description='Kirim 1 untuk mencari langsung ke Open Food Facts bila belum ada di katalog lokal.'),
    ), errors=(422, *CATALOG_ERRORS[1:]), description='Mengembalikan hingga 30 produk per halaman.'),
    ('GET', '/products/generic-presets'): operation('Daftar kategori perkiraan gizi generik',
        many(fields({'id': ID_SCHEMA, 'name': STRING, 'basis': enum('MASS', 'VOLUME'), 'serving': ref('Serving')},
                    'id', 'name', 'basis')),
        description='Daftar kategori umum (air mineral, teh manis, saus sambal, dll.) untuk memperkirakan gizi saat produk belum lengkap.'),
    ('POST', '/products/generic-estimate'): operation('Buat perkiraan gizi generik dari katalog atau preset',
        ref('Product'), status=201,
        body=fields({'query': STRING, 'presetId': ID_SCHEMA, 'productId': ID_SCHEMA, 'barcode': BARCODE}),
        example={'query': 'Aqua air mineral', 'barcode': '8886008101053'},
        errors=(404, 422),
        description='Menghitung rata-rata produk sejenis di Open Food Facts/katalog bila ada, dengan fallback ke preset kategori.'),
    ('GET', '/products/barcode/{barcode}'): operation('Cari produk dari barcode', ref('Product'), errors=CATALOG_ERRORS,
                                                      description='Mendukung UPC-A 12 digit maupun EAN-13. Hasil Open Food Facts disimpan di cache lokal.'),
    ('GET', '/products/{id}'): operation('Ambil detail produk', ref('Product'), errors=CATALOG_ERRORS),
    ('POST', '/products/{id}/refresh'): operation('Segarkan detail produk dari sumber', ref('Product'), errors=CATALOG_ERRORS),
    ('GET', '/regional-foods'): operation('Cari makanan daerah dari AmbatuEat', many(REGIONAL_SUMMARY, maxItems=100),
                                           query=(Q,), errors=(422, *PARTNER_ERRORS)),
    ('GET', '/regional-foods/{id}'): operation('Ambil detail makanan daerah dari AmbatuEat',
        fields(REGIONAL_FIELDS, *REGIONAL_FIELDS), errors=(404, *PARTNER_ERRORS),
        description='Nilai gizi ditampilkan bersama varian porsi sesuai data sumber.'),
    ('GET', '/walking-trails'): operation('Daftar jalur kuliner AmbatuEat', many(TRAIL, maxItems=100),
        query=(parameter('area', {'type': 'string', 'maxLength': 100}, description='Filter nama daerah/kota.'),
               parameter('limit', {'type': 'integer', 'minimum': 1, 'maximum': 100, 'default': 20})),
        errors=(422, *PARTNER_ERRORS)),
    ('GET', '/walking-trails/{id}'): operation('Detail jalur dan titik singgah AmbatuEat', TRAIL,
        errors=(404, *PARTNER_ERRORS), description='Urutan stops mengikuti mitra. foodIds dapat dibuka melalui /regional-foods/{id}.'),
    ('GET', '/manual-products'): operation('Daftar produk pribadi', PRODUCTS, query=(PAGE,), errors=(422,),
                                           description='Mengembalikan hingga 30 produk buatan pengguna per halaman.'),
    ('POST', '/manual-products'): operation('Simpan produk pribadi', ref('Product'), status=201, body=ref('ManualProductInput'),
                                            example={'name': 'Oat Instan', 'brand': 'Contoh', 'basis': 'MASS',
                                                     'serving': {'quantity': 35, 'unit': 'g'},
                                                     'nutrientsPer100': {'energy': 370, 'protein': 12, 'sugar': 1, 'sodium': 5}}),
    ('PUT', '/manual-products/{id}'): operation('Ubah produk pribadi', ref('Product'), body=ref('ManualProductInput'),
                                                example={'name': 'Oat Instan', 'basis': 'MASS', 'nutrientsPer100': {'energy': 370, 'sodium': 5}},
                                                errors=(404,)),
    ('DELETE', '/manual-products/{id}'): operation('Hapus produk pribadi', status=204, errors=(404,)),
    ('GET', '/preferences'): operation('Ambil preferensi gizi pengguna', many(ref('Preference'))),
    ('PUT', '/preferences/{id}'): operation('Atur preferensi gizi', ref('Preference'), body=ref('PreferenceUpdate'),
                                            example={'value': 15}, errors=(404,),
                                            description='Gunakan {value} untuk batas gula (g) / natrium (mg), atau {ingredients: [...]} untuk bahan yang dihindari.'),
    ('DELETE', '/preferences/{id}'): operation('Kosongkan preferensi gizi', status=204, errors=(404,)),
    ('POST', '/assessment/product'): operation('Nilai produk untuk satu porsi', ref('ProductAssessment'),
        body=fields({'productId': ID_SCHEMA, 'portion': ref('Portion')}, 'productId', 'portion'),
        example={'productId': 'prod-123', 'portion': {'quantity': 200, 'unit': 'ml'}},
        errors=(404,)),
    ('POST', '/assessment/meal'): operation('Nilai kombinasi hidangan', ref('MealAssessment'), body=ITEMS,
        example={'items': [{'productId': 'prod-123', 'productName': 'Oat Instan', 'quantity': 35, 'unit': 'g', 'source': 'USER_ENTERED'}]},
        errors=(404,)),
    ('POST', '/assessment/compare'): operation('Bandingkan maksimal tiga produk', many(ref('ComparisonColumn')),
        body=fields({'productIds': many(ID_SCHEMA, minItems=1, maxItems=3, uniqueItems=True), 'portion': ref('Portion')}, 'productIds'),
        example={'productIds': ['prod-1', 'prod-2'], 'portion': {'quantity': 100, 'unit': 'g'}},
        errors=(404,)),
    ('GET', '/nutrition-plan'): operation('Ambil target plan aktif AmbatuFit', {
        'anyOf': [{'type': 'null'}, fields({
            'sourceName': enum('Ambatufit'), 'planId': ID_SCHEMA, 'version': {'type': 'integer', 'minimum': 1},
            'receivedAt': {'type': 'string', 'format': 'date-time'},
            'checkedAt': {'type': 'string', 'format': 'date-time'},
            'updatedAt': {'type': 'string', 'format': 'date-time'},
            'targets': many(fields({'key': STRING, 'label': STRING, 'valueLabel': STRING}, 'key', 'label', 'valueLabel')),
        }, 'sourceName', 'planId', 'version', 'receivedAt', 'checkedAt', 'updatedAt', 'targets')],
    }, errors=PARTNER_ERRORS, description='Memerlukan akun AmbatuFit tertaut. Mengembalikan null jika akun belum ditautkan atau belum ada plan aktif.'),
    ('GET', '/nutrition-plan/conflicts'): operation('Periksa konflik Nutrition Plan', many({'type': 'object'}, maxItems=0),
                                                    description='Plan AmbatuFit menyediakan target harian. Kontrak batas per porsi masih ditunggu.'),
    ('GET', '/nutrition-plan/booking-offer'): operation('Periksa penawaran konsultasi', {
        'anyOf': [{'type': 'null'}, fields({
            'recommended': {'type': 'boolean'}, 'sourceName': enum('Ambatufit'), 'planId': ID_SCHEMA,
            'safetyLevel': enum('review_recommended', 'urgent'),
            'safetyNotes': many(STRING),
            'professionals': many(fields({'id': ID_SCHEMA, 'name': STRING, 'specialty': STRING, 'description': STRING},
                                         'id', 'name', 'specialty', 'description')),
        }, 'recommended', 'sourceName', 'planId', 'safetyLevel', 'safetyNotes', 'professionals')],
    }, errors=PARTNER_ERRORS, description='Mengembalikan daftar ahli gizi AmbatuFit saat plan aktif menandai review_recommended atau urgent.'),
    ('GET', '/nutrition-plan/professionals/{id}/slots'): operation('Cek slot jadwal ahli gizi AmbatuFit', {
        'type': ['object', 'array'],
    }, query=(parameter('date', DATE, description='Tanggal target (YYYY-MM-DD).'),
              parameter('from', DATE, description='Tanggal awal (YYYY-MM-DD).'),
              parameter('to', DATE, description='Tanggal akhir (YYYY-MM-DD).')),
        errors=(404, *PARTNER_ERRORS),
        description='Meneruskan ketersediaan slot ahli gizi dari Partner API AmbatuFit.'),
    ('GET', '/nutrition-plan/bookings'): operation('Riwayat booking konsultasi AmbatuFit', {
        'type': ['object', 'array'],
    }, query=(parameter('status', STRING, description='Filter status booking.'),
              parameter('limit', {'type': 'integer', 'minimum': 1, 'maximum': 100}),
              parameter('offset', {'type': 'integer', 'minimum': 0})),
        errors=PARTNER_ERRORS,
        description='Mengambil daftar riwayat booking konsultasi dari Partner API AmbatuFit.'),
    ('POST', '/nutrition-plan/bookings'): operation('Buat booking konsultasi AmbatuFit', {
        'type': 'object',
    }, status=201, body={'type': 'object'},
        errors=(422, *PARTNER_ERRORS),
        description='Membuat janji konsultasi ahli gizi melalui Partner API AmbatuFit.'),
    ('GET', '/favorites'): operation('Daftar hidangan favorit', FAVORITES, query=(PAGE,), errors=(422,),
                                     description='Mengembalikan hingga 50 hidangan favorit per halaman.'),
    ('POST', '/favorites'): operation('Simpan hidangan favorit', ref('Favorite'), status=201, body=ref('FavoriteInput'),
                                      example={'name': 'Sarapan Oat', 'slotHint': 'SARAPAN',
                                               'items': [{'productId': 'prod-123', 'productName': 'Oat Instan', 'quantity': 35, 'unit': 'g', 'source': 'USER_ENTERED'}]},
                                      errors=(404,)),
    ('GET', '/favorites/{id}'): operation('Ambil hidangan favorit', ref('Favorite'), errors=(404,)),
    ('PUT', '/favorites/{id}'): operation('Ubah hidangan favorit', ref('Favorite'), body=ref('FavoriteInput'), errors=(404,)),
    ('DELETE', '/favorites/{id}'): operation('Hapus hidangan favorit', status=204, errors=(404,)),
    ('GET', '/meal-plans'): operation('Daftar jadwal makan', many(ref('MealPlan')),
                                     query=(parameter('from', DATE, description='Tanggal awal inklusif (YYYY-MM-DD).'),
                                            parameter('to', DATE, description='Tanggal akhir inklusif (YYYY-MM-DD).')),
                                     errors=(422,)),
    ('GET', '/consumption/daily-targets'): operation('Ambil target gizi harian', ref('DailyTargets'), errors=PARTNER_ERRORS,
                                                     description='Target energi, protein, karbohidrat, dan lemak dari AmbatuFit (kosong jika belum ditautkan).'),
    ('GET', '/consumption/daily-summary'): operation('Hitung ringkasan gizi harian', ref('DailySummary'), query=(
        parameter('date', DATE, required=True, description='Tanggal lokal (YYYY-MM-DD).'),
        parameter('timezone', {'type': 'string', 'maxLength': 100, 'example': 'Asia/Jakarta'}, required=True,
                  description='Zona waktu IANA, mis. Asia/Jakarta.'),
    ), errors=(422,)),
    ('POST', '/restaurants/search'): operation('Cari titik kuliner AmbatuEat dari rencana makan', many(fields({
        'id': ID_SCHEMA, 'name': STRING, 'address': STRING, 'distanceLabel': STRING, 'matchedMenu': STRING,
        'trailId': ID_SCHEMA, 'latitude': {'type': 'number'}, 'longitude': {'type': 'number'},
    }, 'id', 'name')),
        body=fields({'planId': ID_SCHEMA, 'location': {'type': 'object'}}, 'planId', 'location'),
        example={'planId': 'plan-1', 'location': {'kind': 'MANUAL', 'text': 'Yogyakarta'}},
        errors=(404, 422, *PARTNER_ERRORS),
        description='Mencocokkan lokasi manual (text) atau koordinat GPS (latitude/longitude) dengan titik singgah AmbatuEat.'),
    ('GET', '/restaurants/locations'): operation('Cari saran lokasi AmbatuEat',
        many(fields({'title': STRING, 'kind': STRING}, 'title', 'kind')),
        query=(parameter('q', {'type': 'string', 'maxLength': 160}),), errors=(422, *PARTNER_ERRORS),
        description='Mengembalikan saran area dan titik singgah dari jalur kuliner AmbatuEat.'),
    ('GET', '/sync'): operation('Ambil snapshot sinkronisasi', ref('SyncSnapshot'),
                                description='Mengambil seluruh jadwal makan (plans) dan catatan konsumsi aktif milik akun.'),
    ('POST', '/sync'): operation('Kirim antrean operasi offline', many(ref('SyncResult')),
        body=fields({'operations': many(ref('SyncOperation'), minItems=1, maxItems=50)}, 'operations'),
        example={'operations': [{'opId': 'op-1', 'entityType': 'MEAL_PLAN', 'entityId': 'plan-1', 'op': 'CREATE', 'baseVersion': 0,
                                 'payload': {'id': 'plan-1', 'date': '2026-12-06', 'slot': 'SARAPAN', 'title': 'Sarapan Oat', 'items': []}}]},
        description='Memproses 1–50 mutasi secara idempoten. Gunakan opId sama saat mengirim ulang operasi identik.'),
    ('GET', '/partner/products/barcode/{barcode}'): operation('Cari produk katalog bersama', ref('Product'), errors=CATALOG_ERRORS),
    ('POST', '/partner/products/generic-estimate'): operation('Perkiraan gizi generik dari nama hidangan untuk mitra',
        ref('Product'),
        body=fields({'query': STRING, 'presetId': ID_SCHEMA}),
        example={'query': 'Mi Instan'},
        errors=(404, 422, *PARTNER_ERRORS),
        description='Memperkirakan energi, protein, karbohidrat, lemak, dan basis (per 100 g / 100 ml) tanpa barcode. Mengembalikan 404 jika nama makanan tidak dikenali.'),
    ('POST', '/partner/assessment/product'): operation('Nilai produk untuk mitra', ref('ProductAssessment'), body=fields({
        'barcode': BARCODE, 'portion': ref('Portion'),
        'preferences': many(fields({'id': enum('sugar', 'sodium', 'ingredients'), 'value': SCHEMAS['Preference']['properties']['value'],
                                    'ingredients': many(STRING, maxItems=50)}, 'id'), maxItems=3),
    }, 'barcode', 'portion'), example={'barcode': '3017620422003', 'portion': {'quantity': 30, 'unit': 'g'}}, errors=CATALOG_ERRORS),
}


TAG_DEFINITIONS = [
    {'name': 'Sistem', 'description': 'Pemeriksaan kesehatan layanan dan kesiapan database.'},
    {'name': 'Autentikasi & Profil', 'description': 'Daftar, masuk, profil pengguna, dan tautan akun AmbatuFit opsional.'},
    {'name': 'Katalog Produk', 'description': 'Pencarian barcode/teks (Open Food Facts + cache), perkiraan gizi generik, dan produk pribadi.'},
    {'name': 'Preferensi & Penilaian Gizi', 'description': 'Aturan batas gula/natrium/bahan dan penilaian produk, hidangan, atau perbandingan.'},
    {'name': 'Rencana Makan & Konsumsi', 'description': 'Hidangan favorit, jadwal makan, ringkasan harian, dan sinkronisasi offline.'},
    {'name': 'Integrasi AmbatuFit', 'description': 'Target Nutrition Plan, deteksi konflik, dan penawaran konsultasi ahli (butuh tautan AmbatuFit).'},
    {'name': 'Integrasi AmbatuEat', 'description': 'Katalog makanan daerah, jalur kuliner, dan pencarian restoran terdekat.'},
    {'name': 'API Mitra (Server-to-Server)', 'description': 'Rute lintas layanan menggunakan header X-API-Key.'},
]


def _tag_for_path(path, auth):
    if auth == 'partner':
        return 'API Mitra (Server-to-Server)'
    if path == '/health':
        return 'Sistem'
    if path.startswith('/auth'):
        return 'Autentikasi & Profil'
    if path.startswith('/products') or path.startswith('/manual-products'):
        return 'Katalog Produk'
    if path.startswith('/preferences') or path.startswith('/assessment'):
        return 'Preferensi & Penilaian Gizi'
    if path.startswith('/nutrition-plan'):
        return 'Integrasi AmbatuFit'
    if path.startswith('/regional-foods') or path.startswith('/walking-trails') or path.startswith('/restaurants'):
        return 'Integrasi AmbatuEat'
    return 'Rencana Makan & Konsumsi'


API_DESCRIPTION = """API backend untuk **AmbatuNourish** (katalog produk pangan, perkiraan gizi generik, penilaian sesuai preferensi pengguna, perencanaan makan, catatan konsumsi harian, dan integrasi mitra).

### Cara Mencoba di Halaman Ini
1. Jalankan **`POST /auth/register`** atau **`POST /auth/login`** lalu salin nilai **`token`** dari respons.
2. Klik tombol **Authorize** di kanan atas, tempel token pada **`BearerAuth`**, lalu klik **Authorize**.
3. Semua endpoint personal sekarang bisa langsung dicoba lewat tombol **Try it out**.

### Ringkasan Akses & Integrasi
- **Autentikasi Mandiri:** Daftar dan masuk berjalan langsung di server AmbatuNourish (`Authorization: Bearer <token>`).
- **AmbatuFit (Opsional):** Tautkan akun lewat **`POST /auth/ambatufit/link`** untuk menarik target Nutrition Plan, penawaran konsultasi ahli, dan mengirim catatan makan ke monitoring.
- **AmbatuEat & Open Food Facts:** Pencarian makanan daerah, jalur kuliner, dan lookup barcode ditangani langsung oleh server tanpa API key di sisi mobile.
- **Format Error Standar:** `{ "status": <kode>, "code": "<KODE_ERROR>", "message": "<pesan>", "data": { "<field>": { "message": "..." } } }`."""


def build_openapi(routes, id_pattern):
    paths = {}
    for method, route, auth, _ in routes:
        name = 'barcode' if '/barcode/' in route else 'id'
        path = public_path(route).replace(id_pattern, '{' + name + '}')
        spec = OPERATIONS[(method, path)]
        responses = {**spec['responses']}
        if auth != 'none':
            responses.setdefault('401', error_response(401))
        if auth in ('user', 'token'):
            responses.setdefault('503', error_response(503))
        if auth == 'user':
            for code in PARTNER_ERRORS:
                responses.setdefault(str(code), error_response(code))
        if 'requestBody' in spec:
            for code in (413, 415, 422):
                responses.setdefault(str(code), error_response(code))
        responses['default'] = {'description': 'Error API', 'content': json_body(ref('Error'))}
        params = list(spec.get('parameters', ()))
        if id_pattern in route:
            schema = BARCODE if name == 'barcode' else ID_SCHEMA
            if route.startswith('/preferences/'):
                schema = enum('sugar', 'sodium', 'ingredients')
            params.insert(0, parameter(name, schema, location='path', required=True))
        tag = _tag_for_path(path, auth)
        doc = {**spec, 'responses': responses, 'tags': [tag]}
        if params:
            doc['parameters'] = params
        if auth != 'none':
            doc['security'] = [{'PartnerKey' if auth == 'partner' else 'BearerAuth': []}]
        paths.setdefault(path, {})[method.lower()] = doc

    return {
        'openapi': '3.1.0',
        'info': {'title': 'AmbatuNourish API', 'version': '1.0.0',
                 'description': API_DESCRIPTION},
        'servers': [{'url': API_BASE}],
        'tags': TAG_DEFINITIONS,
        'externalDocs': {'description': 'Panduan Ringkas & Contoh JSON (backend/API.md)',
                         'url': 'https://github.com/bellechillguy/AmbatuNourish/blob/backend/backend/API.md'},
        'paths': paths,
        'components': {
            'schemas': SCHEMAS,
            'securitySchemes': {
                'BearerAuth': {'type': 'http', 'scheme': 'bearer'},
                'PartnerKey': {'type': 'apiKey', 'in': 'header', 'name': 'X-API-Key'},
            },
        },
    }
