/**
 * Food Catalog (supporting). Mobile → backend AmbatuNourish; backend → Open Food Facts lewat ACL.
 * Mobile TIDAK memanggil Open Food Facts langsung (requirements §7.4.1, §8.5).
 */
import { config } from '../shared/api/config';
import { AppError } from '../shared/api/errors';
import { request } from '../shared/api/ApiService';
import { emptyFacts } from '../shared/domain/nutrients';
import type { GenericPreset, ManualProductInput, NutrientKey, Product, ProductSummary } from '../shared/domain/types';
import { DEMO_BARCODE_NOT_FOUND, demoProducts } from './fixtures';
import { delay, ensureOnline } from './network';

export type SourceFilter = 'ALL' | 'OPEN_FOOD_FACTS' | 'USER_ENTERED';

export interface GenericEstimateInput {
  query?: string;
  presetId?: string;
  productId?: string;
  barcode?: string;
}

export interface CatalogService {
  lookupBarcode(barcode: string): Promise<Product | null>;
  search(query: string, filter: SourceFilter, discover?: boolean): Promise<ProductSummary[]>;
  getProduct(id: string): Promise<Product>;
  listMyProducts(): Promise<ProductSummary[]>;
  listGenericPresets(): Promise<GenericPreset[]>;
  estimateGeneric(input: GenericEstimateInput): Promise<Product>;
  createManualProduct(input: ManualProductInput): Promise<Product>;
  updateManualProduct(id: string, input: ManualProductInput): Promise<Product>;
  deleteManualProduct(id: string): Promise<void>;
  refresh(id: string): Promise<Product>;
}

export function toSummary(p: Product): ProductSummary {
  const size = p.serving ? `${p.serving.quantity} ${p.serving.unit}` : undefined;
  return {
    id: p.id,
    name: p.name,
    brand: p.brand,
    sizeLabel: size,
    source: p.source,
    completeness: p.completeness,
    verification: p.verification,
  };
}

const DISPLAY_DEFAULT: NutrientKey[] = ['energy', 'protein', 'sugar', 'fat', 'sodium'];

function buildManual(id: string, input: ManualProductInput, createdAt: string): Product {
  const per100 = { ...emptyFacts(), ...input.nutrientsPer100 };
  const keys: NutrientKey[] = ['energy', 'fat', 'protein', 'sugar', 'sodium'];
  const missing = keys.filter((k) => per100[k] === null);
  return {
    id,
    name: input.name,
    brand: input.brand,
    barcode: input.barcode,
    basis: input.basis,
    serving: input.serving,
    nutrientsPer100: per100,
    displayNutrients: keys,
    source: 'USER_ENTERED',
    verification: 'UNVERIFIED',
    completeness: missing.length === 0 ? 'COMPLETE' : missing.length === keys.length ? 'INSUFFICIENT' : 'INCOMPLETE',
    missingFields: missing,
    createdAt,
  };
}

class HttpCatalogService implements CatalogService {
  async lookupBarcode(barcode: string): Promise<Product | null> {
    try {
      return normalize(await request<Product>(`/products/barcode/${encodeURIComponent(barcode)}`));
    } catch (error) {
      if (error instanceof AppError && error.kind === 'NOT_FOUND') return null;
      throw error;
    }
  }

  async search(query: string, filter: SourceFilter, discover = false): Promise<ProductSummary[]> {
    const products = await request<Product[]>('/products', { query: { q: query.trim(), source: filter, discover: discover ? '1' : undefined } });
    return products.map((product) => toSummary(normalize(product)));
  }

  async getProduct(id: string): Promise<Product> {
    return normalize(await request<Product>(`/products/${encodeURIComponent(id)}`));
  }

  async listMyProducts(): Promise<ProductSummary[]> {
    const products: ProductSummary[] = [];
    for (let page = 1; ; page += 1) {
      const batch = await request<Product[]>('/manual-products', { query: { page } });
      products.push(...batch.map((product) => toSummary(normalize(product))));
      if (batch.length < 30) return products;
    }
  }

  listGenericPresets(): Promise<GenericPreset[]> {
    return request<GenericPreset[]>('/products/generic-presets');
  }

  async estimateGeneric(input: GenericEstimateInput): Promise<Product> {
    return normalize(await request<Product>('/products/generic-estimate', { method: 'POST', body: input }));
  }

  async createManualProduct(input: ManualProductInput): Promise<Product> {
    return normalize(await request<Product>('/manual-products', { method: 'POST', body: input }));
  }

  async updateManualProduct(id: string, input: ManualProductInput): Promise<Product> {
    return normalize(await request<Product>(`/manual-products/${encodeURIComponent(id)}`, { method: 'PUT', body: input }));
  }

  deleteManualProduct(id: string): Promise<void> {
    return request(`/manual-products/${encodeURIComponent(id)}`, { method: 'DELETE' });
  }

  async refresh(id: string): Promise<Product> {
    return normalize(await request<Product>(`/products/${encodeURIComponent(id)}/refresh`, { method: 'POST' }));
  }
}

/** Jaga invariant: nutrien yang tidak dikirim backend = null (unknown), bukan 0. */
function normalize(p: Product): Product {
  return {
    ...p,
    nutrientsPer100: { ...emptyFacts(), ...(p.nutrientsPer100 ?? {}) },
    displayNutrients: p.displayNutrients?.length ? p.displayNutrients : DISPLAY_DEFAULT,
    missingFields: p.missingFields ?? [],
  };
}

/* ---------- Mock (DEMO) ---------- */

class MockCatalogService implements CatalogService {
  private products: Product[] = demoProducts.map((p) => ({ ...p }));

  async lookupBarcode(barcode: string): Promise<Product | null> {
    await delay(900);
    ensureOnline();
    if (barcode === DEMO_BARCODE_NOT_FOUND) return null;
    return this.products.find((p) => p.barcode === barcode) ?? null;
  }

  async search(query: string, filter: SourceFilter): Promise<ProductSummary[]> {
    await delay(300);
    ensureOnline();
    const q = query.trim().toLowerCase();
    return this.products
      .filter((p) => filter === 'ALL' || p.source === filter)
      .filter((p) => {
        if (!q) return true;
        if (p.barcode === q) return true;
        const hay = `${p.name} ${p.brand ?? ''}`.toLowerCase();
        return q.split(/\s+/).every((w) => hay.includes(w));
      })
      .map(toSummary);
  }

  async getProduct(id: string): Promise<Product> {
    await delay(250);
    const p = this.products.find((x) => x.id === id);
    if (!p) throw new AppError('NOT_FOUND');
    return { ...p };
  }

  async listMyProducts(): Promise<ProductSummary[]> {
    await delay(200);
    return this.products.filter((p) => p.source === 'USER_ENTERED').map(toSummary);
  }

  async listGenericPresets(): Promise<GenericPreset[]> {
    await delay(100);
    return [
      { id: 'air-mineral', name: 'Air mineral', basis: 'VOLUME', serving: { quantity: 600, unit: 'ml', sourceText: 'per botol rata-rata' } },
      { id: 'teh-manis', name: 'Teh manis kemasan', basis: 'VOLUME', serving: { quantity: 350, unit: 'ml', sourceText: 'per botol rata-rata' } },
      { id: 'susu-uht', name: 'Susu UHT putih', basis: 'VOLUME', serving: { quantity: 250, unit: 'ml', sourceText: 'per kotak rata-rata' } },
      { id: 'roti-tawar', name: 'Roti tawar', basis: 'MASS', serving: { quantity: 60, unit: 'g', sourceText: 'per 2 lembar rata-rata' } },
      { id: 'mi-instan', name: 'Mi instan', basis: 'MASS', serving: { quantity: 85, unit: 'g', sourceText: 'per bungkus rata-rata' } },
      { id: 'saus-sambal', name: 'Saus sambal / cabai', basis: 'VOLUME', serving: { quantity: 15, unit: 'ml', sourceText: 'per sendok makan rata-rata' } },
      { id: 'saus-tomat', name: 'Saus tomat', basis: 'VOLUME', serving: { quantity: 15, unit: 'ml', sourceText: 'per sendok makan rata-rata' } },
      { id: 'kecap-manis', name: 'Kecap manis', basis: 'VOLUME', serving: { quantity: 15, unit: 'ml', sourceText: 'per sendok makan rata-rata' } },
    ];
  }

  async estimateGeneric(input: GenericEstimateInput): Promise<Product> {
    await delay(300);
    ensureOnline();
    const base = input.productId ? this.products.find((p) => p.id === input.productId) : undefined;
    const presets = await this.listGenericPresets();
    const q = (input.query ?? base?.name ?? '').trim().toLowerCase();
    const preset = input.presetId ? presets.find((p) => p.id === input.presetId) : presets.find((p) => q && (p.name.toLowerCase().includes(q)
      || (q.includes('air') || q.includes('aqua')) && p.id === 'air-mineral'
      || (q.includes('sambal') || q.includes('cabe') || q.includes('cabai')) && p.id === 'saus-sambal'
      || q.includes('kecap') && p.id === 'kecap-manis'));
    const per100 = preset?.id === 'air-mineral'
      ? { ...emptyFacts(), energy: 0, protein: 0, carbohydrate: 0, fat: 0, sugar: 0, sodium: 1 }
      : preset?.id === 'saus-sambal'
        ? { ...emptyFacts(), energy: 95, protein: 1.3, carbohydrate: 22, fat: 0.4, sugar: 14, sodium: 1850, transFat: 0, fiber: 1.5 }
        : preset?.id === 'kecap-manis'
          ? { ...emptyFacts(), energy: 270, protein: 4.5, carbohydrate: 63, fat: 0.2, sugar: 55, sodium: 3200, transFat: 0, fiber: 0.5 }
          : { ...emptyFacts(), energy: 62, protein: 3, carbohydrate: 5, fat: 3, sugar: 5, sodium: 45 };
    if (!preset) throw new AppError('NOT_FOUND');
    const merged = { ...per100 };
    if (base) {
      (Object.keys(base.nutrientsPer100) as NutrientKey[]).forEach((k) => {
        if (base.nutrientsPer100[k] !== null) merged[k] = base.nutrientsPer100[k];
      });
    }
    const product: Product = {
      id: `g-${Date.now()}`,
      name: base ? `${base.name} (perkiraan generik)` : `${preset.name} (perkiraan generik)`,
      brand: base?.brand,
      basis: preset.basis,
      basisKnown: true,
      serving: base?.serving ?? preset.serving,
      nutrientsPer100: merged,
      displayNutrients: DISPLAY_DEFAULT,
      source: 'GENERIC_ESTIMATE',
      verification: 'UNVERIFIED',
      completeness: 'COMPLETE',
      missingFields: [],
      createdAt: new Date().toISOString(),
      genericEstimate: { method: 'CATEGORY_PRESET', categoryName: preset.name, scannedBarcode: input.barcode ?? base?.barcode },
    };
    this.products.unshift(product);
    return product;
  }

  async createManualProduct(input: ManualProductInput): Promise<Product> {
    await delay();
    ensureOnline(); // PROPOSED: simpan produk manual butuh koneksi
    const p = buildManual(`u-${Date.now()}`, input, new Date().toISOString());
    this.products.unshift(p);
    return p;
  }

  async updateManualProduct(id: string, input: ManualProductInput): Promise<Product> {
    await delay();
    ensureOnline();
    const idx = this.products.findIndex((p) => p.id === id && p.source === 'USER_ENTERED');
    if (idx < 0) throw new AppError('NOT_FOUND');
    const p = buildManual(id, input, this.products[idx].createdAt ?? new Date().toISOString());
    this.products[idx] = p;
    return p;
  }

  async deleteManualProduct(id: string): Promise<void> {
    await delay();
    ensureOnline();
    this.products = this.products.filter((p) => !(p.id === id && p.source === 'USER_ENTERED'));
  }

  async refresh(id: string): Promise<Product> {
    await delay(600);
    ensureOnline();
    const idx = this.products.findIndex((p) => p.id === id);
    if (idx < 0) throw new AppError('NOT_FOUND');
    this.products[idx] = { ...this.products[idx], isStale: false, fetchedAt: new Date().toISOString() };
    return { ...this.products[idx] };
  }
}

export const catalogService: CatalogService = config.useMock ? new MockCatalogService() : new HttpCatalogService();
