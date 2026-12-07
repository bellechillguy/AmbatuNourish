from collections import Counter

from .common import NUTRIENTS, completeness, iso, missing, new_id, optional_fields


GENERIC_PRESETS = (
    {
        'id': 'air-mineral',
        'name': 'Air mineral',
        'searchQuery': 'air mineral',
        'keywords': ('air mineral', 'air minum', 'air putih', 'aqua', 'le minerale', 'cleo', 'ades', 'vit', 'pristine'),
        'basis': 'VOLUME',
        'serving': {'quantity': 600, 'unit': 'ml', 'sourceText': 'per botol rata-rata'},
        'nutrientsPer100': {'energy': 0, 'protein': 0, 'carbohydrate': 0, 'fat': 0, 'sugar': 0, 'sodium': 1, 'transFat': 0, 'fiber': 0},
    },
    {
        'id': 'teh-manis',
        'name': 'Teh manis kemasan',
        'searchQuery': 'teh manis',
        'keywords': ('teh', 'teh manis', 'teh botol', 'teh pucuk', 'teh kotak', 'fruitea', 'iced tea'),
        'basis': 'VOLUME',
        'serving': {'quantity': 350, 'unit': 'ml', 'sourceText': 'per botol rata-rata'},
        'nutrientsPer100': {'energy': 36, 'protein': 0, 'carbohydrate': 9, 'fat': 0, 'sugar': 8.5, 'sodium': 10, 'transFat': 0, 'fiber': 0},
    },
    {
        'id': 'kopi-susu',
        'name': 'Kopi susu kemasan',
        'searchQuery': 'kopi susu',
        'keywords': ('kopi', 'kopi susu', 'coffee', 'latte', 'kapal api', 'good day', 'nescafe'),
        'basis': 'VOLUME',
        'serving': {'quantity': 220, 'unit': 'ml', 'sourceText': 'per botol/kaleng rata-rata'},
        'nutrientsPer100': {'energy': 65, 'protein': 1.8, 'carbohydrate': 10, 'fat': 2, 'sugar': 8, 'sodium': 35, 'transFat': 0, 'fiber': 0},
    },
    {
        'id': 'susu-uht',
        'name': 'Susu UHT putih',
        'searchQuery': 'susu uht',
        'keywords': ('susu', 'susu uht', 'milk', 'full cream', 'ultra milk', 'frisian flag', 'greenfields'),
        'basis': 'VOLUME',
        'serving': {'quantity': 250, 'unit': 'ml', 'sourceText': 'per kotak rata-rata'},
        'nutrientsPer100': {'energy': 62, 'protein': 3.2, 'carbohydrate': 4.8, 'fat': 3.4, 'sugar': 4.8, 'sodium': 45, 'transFat': 0, 'fiber': 0},
    },
    {
        'id': 'minuman-isotonik',
        'name': 'Minuman isotonik',
        'searchQuery': 'isotonik',
        'keywords': ('isotonik', 'pocari', 'mizone', 'hydro coco', 'elektrolit'),
        'basis': 'VOLUME',
        'serving': {'quantity': 500, 'unit': 'ml', 'sourceText': 'per botol rata-rata'},
        'nutrientsPer100': {'energy': 24, 'protein': 0, 'carbohydrate': 6, 'fat': 0, 'sugar': 5.5, 'sodium': 45, 'transFat': 0, 'fiber': 0},
    },
    {
        'id': 'yogurt-minum',
        'name': 'Minuman yogurt',
        'searchQuery': 'yogurt drink',
        'keywords': ('yogurt', 'yoghurt', 'cimory', 'yakult'),
        'basis': 'VOLUME',
        'serving': {'quantity': 200, 'unit': 'ml', 'sourceText': 'per botol rata-rata'},
        'nutrientsPer100': {'energy': 72, 'protein': 2.5, 'carbohydrate': 13, 'fat': 1.2, 'sugar': 11, 'sodium': 45, 'transFat': 0, 'fiber': 0},
    },
    {
        'id': 'roti-tawar',
        'name': 'Roti tawar',
        'searchQuery': 'roti tawar',
        'keywords': ('roti', 'roti tawar', 'sari roti', 'bread', 'toast'),
        'basis': 'MASS',
        'serving': {'quantity': 60, 'unit': 'g', 'sourceText': 'per 2 lembar rata-rata'},
        'nutrientsPer100': {'energy': 265, 'protein': 8.5, 'carbohydrate': 50, 'fat': 3.2, 'sugar': 5, 'sodium': 450, 'transFat': 0, 'fiber': 2.5},
    },
    {
        'id': 'mi-instan',
        'name': 'Mi instan',
        'searchQuery': 'mi instan',
        'keywords': ('mi', 'mie', 'mi instan', 'mie instan', 'indomie', 'mie sedaap', 'sarimi', 'pop mie'),
        'basis': 'MASS',
        'serving': {'quantity': 85, 'unit': 'g', 'sourceText': 'per bungkus rata-rata'},
        'nutrientsPer100': {'energy': 440, 'protein': 9.5, 'carbohydrate': 62, 'fat': 17, 'sugar': 4.5, 'sodium': 1150, 'transFat': 0, 'fiber': 3},
    },
    {
        'id': 'biskuit',
        'name': 'Biskuit / crackers',
        'searchQuery': 'biskuit',
        'keywords': ('biskuit', 'biscuit', 'crackers', 'wafer', 'cookies', 'roma', 'oreo', 'malkist'),
        'basis': 'MASS',
        'serving': {'quantity': 30, 'unit': 'g', 'sourceText': 'per sajian rata-rata'},
        'nutrientsPer100': {'energy': 470, 'protein': 7, 'carbohydrate': 68, 'fat': 18, 'sugar': 18, 'sodium': 350, 'transFat': 0, 'fiber': 2},
    },
    {
        'id': 'keripik-kentang',
        'name': 'Keripik / snack asin',
        'searchQuery': 'keripik kentang',
        'keywords': ('keripik', 'chips', 'chitato', 'lays', 'taro', 'snack'),
        'basis': 'MASS',
        'serving': {'quantity': 35, 'unit': 'g', 'sourceText': 'per bungkus kecil rata-rata'},
        'nutrientsPer100': {'energy': 530, 'protein': 6.5, 'carbohydrate': 53, 'fat': 33, 'sugar': 1.5, 'sodium': 520, 'transFat': 0, 'fiber': 4},
    },
    {
        'id': 'madu',
        'name': 'Madu',
        'searchQuery': 'madu',
        'keywords': ('madu', 'honey', 'madurasa'),
        'basis': 'MASS',
        'serving': {'quantity': 20, 'unit': 'g', 'sourceText': 'per sendok makan rata-rata'},
        'nutrientsPer100': {'energy': 304, 'protein': 0.3, 'carbohydrate': 82.4, 'fat': 0, 'sugar': 82.1, 'sodium': 4, 'transFat': 0, 'fiber': 0.2},
    },
    {
        'id': 'saus-sambal',
        'name': 'Saus sambal / cabai',
        'searchQuery': 'saus sambal',
        'keywords': ('saus sambal', 'saus cabe', 'saus cabai', 'sambal', 'chili sauce', 'dua belibis', 'jawara'),
        'basis': 'VOLUME',
        'serving': {'quantity': 15, 'unit': 'ml', 'sourceText': 'per sendok makan rata-rata'},
        'nutrientsPer100': {'energy': 95, 'protein': 1.3, 'carbohydrate': 22, 'fat': 0.4, 'sugar': 14, 'sodium': 1850, 'transFat': 0, 'fiber': 1.5},
    },
    {
        'id': 'saus-tomat',
        'name': 'Saus tomat',
        'searchQuery': 'saus tomat',
        'keywords': ('saus tomat', 'tomato sauce', 'ketchup', 'del monte'),
        'basis': 'VOLUME',
        'serving': {'quantity': 15, 'unit': 'ml', 'sourceText': 'per sendok makan rata-rata'},
        'nutrientsPer100': {'energy': 105, 'protein': 1.2, 'carbohydrate': 25, 'fat': 0.2, 'sugar': 21, 'sodium': 1050, 'transFat': 0, 'fiber': 1.2},
    },
    {
        'id': 'kecap-manis',
        'name': 'Kecap manis',
        'searchQuery': 'kecap manis',
        'keywords': ('kecap', 'kecap manis', 'sweet soy sauce', 'bango', 'sedaap kecap'),
        'basis': 'VOLUME',
        'serving': {'quantity': 15, 'unit': 'ml', 'sourceText': 'per sendok makan rata-rata'},
        'nutrientsPer100': {'energy': 270, 'protein': 4.5, 'carbohydrate': 63, 'fat': 0.2, 'sugar': 55, 'sodium': 3200, 'transFat': 0, 'fiber': 0.5},
    },
    {
        'id': 'mayones',
        'name': 'Mayones / saus salad',
        'searchQuery': 'mayones',
        'keywords': ('mayones', 'mayonnaise', 'mayo', 'maestro', 'kewpie'),
        'basis': 'MASS',
        'serving': {'quantity': 15, 'unit': 'g', 'sourceText': 'per sendok makan rata-rata'},
        'nutrientsPer100': {'energy': 640, 'protein': 1.2, 'carbohydrate': 4, 'fat': 68, 'sugar': 3, 'sodium': 620, 'transFat': 0, 'fiber': 0},
    },
    {
        'id': 'santan',
        'name': 'Santan kemasan',
        'searchQuery': 'santan',
        'keywords': ('santan', 'coconut milk', 'coconut cream', 'kara', 'sasa santan'),
        'basis': 'VOLUME',
        'serving': {'quantity': 65, 'unit': 'ml', 'sourceText': 'per kemasan kecil rata-rata'},
        'nutrientsPer100': {'energy': 210, 'protein': 2.2, 'carbohydrate': 3.5, 'fat': 21, 'sugar': 2, 'sodium': 20, 'transFat': 0, 'fiber': 1},
    },
    {
        'id': 'selai-cokelat',
        'name': 'Selai / olesan manis',
        'searchQuery': 'selai cokelat',
        'keywords': ('selai', 'jam', 'spread', 'nutella', 'ceres', 'morin', 'ovomaltine'),
        'basis': 'MASS',
        'serving': {'quantity': 20, 'unit': 'g', 'sourceText': 'per sendok makan rata-rata'},
        'nutrientsPer100': {'energy': 530, 'protein': 5.5, 'carbohydrate': 58, 'fat': 30, 'sugar': 52, 'sodium': 65, 'transFat': 0, 'fiber': 3},
    },
    {
        'id': 'keju',
        'name': 'Keju cheddar / oles',
        'searchQuery': 'keju cheddar',
        'keywords': ('keju', 'cheese', 'cheddar', 'kraft', 'prochiz', 'meg cheese'),
        'basis': 'MASS',
        'serving': {'quantity': 30, 'unit': 'g', 'sourceText': 'per sajian rata-rata'},
        'nutrientsPer100': {'energy': 350, 'protein': 20, 'carbohydrate': 4, 'fat': 28, 'sugar': 1.5, 'sodium': 1100, 'transFat': 0.5, 'fiber': 0},
    },
    {
        'id': 'sosis-nugget',
        'name': 'Nugget / sosis olahan',
        'searchQuery': 'nugget ayam',
        'keywords': ('nugget', 'sosis', 'so good', 'fiesta', 'kanzler', 'champ'),
        'basis': 'MASS',
        'serving': {'quantity': 50, 'unit': 'g', 'sourceText': 'per sajian rata-rata'},
        'nutrientsPer100': {'energy': 245, 'protein': 12, 'carbohydrate': 14, 'fat': 15, 'sugar': 1.5, 'sodium': 680, 'transFat': 0, 'fiber': 0.8},
    },
)

PRESET_BY_ID = {preset['id']: preset for preset in GENERIC_PRESETS}


def list_presets():
    return [{'id': p['id'], 'name': p['name'], 'basis': p['basis'], 'serving': p['serving']} for p in GENERIC_PRESETS]


def find_preset(query='', preset_id=None):
    if preset_id:
        if preset_id not in PRESET_BY_ID:
            raise missing()
        return PRESET_BY_ID[preset_id]
    needle = query.strip().casefold()
    if not needle:
        return None
    best, best_score = None, 0
    words = set(needle.split())
    for preset in GENERIC_PRESETS:
        if needle == preset['name'].casefold():
            return preset
        for kw in preset['keywords']:
            score = 0
            if kw in needle:
                score = len(kw) + 10
            elif any(w in kw.split() for w in words if len(w) >= 3):
                score = max((len(w) for w in words if w in kw.split()), default=0)
            if score > best_score:
                best, best_score = preset, score
    return best


def average_from_products(products, target_basis=None):
    usable = [p for p in products if p.get('basisKnown', True) and p.get('nutrientsPer100')
              and any(p['nutrientsPer100'].get(k) is not None for k in NUTRIENTS[:6])]
    if target_basis:
        matching_basis = [p for p in usable if p['basis'] == target_basis]
        if matching_basis:
            usable = matching_basis
    if not usable:
        return None
    basis = target_basis if target_basis and any(p['basis'] == target_basis for p in usable) else Counter(
        p['basis'] for p in usable).most_common(1)[0][0]
    cohort = [p for p in usable if p['basis'] == basis]
    averaged = {}
    for key in NUTRIENTS:
        vals = [p['nutrientsPer100'][key] for p in cohort if p['nutrientsPer100'].get(key) is not None]
        averaged[key] = round(sum(vals) / len(vals), 1) if vals else None
    servings = [p['serving'] for p in cohort if p.get('serving') and p['serving'].get('unit') == ('ml' if basis == 'VOLUME' else 'g')]
    serving = None
    if servings:
        avg_qty = round(sum(s['quantity'] for s in servings) / len(servings), 1)
        serving = {'quantity': avg_qty, 'unit': servings[0]['unit'], 'sourceText': 'per sajian rata-rata'}
    samples = []
    for p in cohort:
        label = p['name']
        if p.get('brand') and p['brand'].casefold() not in label.casefold():
            label = f"{p['brand']} {label}"
        if label not in samples:
            samples.append(label)
        if len(samples) == 3:
            break
    return basis, averaged, serving, len(cohort), samples


def build_generic_product(name, basis, values, *, serving=None, method, category_name=None,
                          sample_count=0, sample_names=(), scanned_barcode=None):
    state, missing_fields = completeness(values)
    return {
        'id': new_id(),
        'name': name,
        'basis': basis,
        'basisKnown': True,
        'nutrientsPer100': values,
        'displayNutrients': list(NUTRIENTS),
        'source': 'GENERIC_ESTIMATE',
        'verification': 'UNVERIFIED',
        'completeness': state,
        'missingFields': missing_fields,
        'createdAt': iso(),
        'genericEstimate': {
            'method': method,
            **optional_fields(
                categoryName=category_name,
                sampleCount=sample_count if sample_count else None,
                sampleNames=list(sample_names) if sample_names else None,
                scannedBarcode=scanned_barcode,
            ),
        },
        **optional_fields(serving=serving),
    }
