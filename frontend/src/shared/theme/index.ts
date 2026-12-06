export * from './colors';
export * from './typography';

/** Jarak kecil mengelompokkan elemen, jarak besar memisahkan bagian layar. */
export const spacing = {
  xxs: 2,
  xs: 4,
  s: 8,
  m: 12,
  ml: 14,
  l: 16,
  xl: 24,
  xxl: 32,
  screen: 20,
} as const;

/** Radius berdasarkan ukuran permukaan. */
export const radius = {
  chip: 6,
  tile: 10,
  field: 12,
  surface: 14,
  verdict: 18,
  sheet: 24,
  pill: 999,
} as const;

/**
 * Hitung radius sudut dalam secara konsentris terhadap container luar:
 * 1. Samakan titik pusat lengkungan: outerRadius - padding
 * 2. Kurangi ketebalan border container luar: outerRadius - borderWidth - padding
 * 3. Jika padding lebar hingga hasil < outerRadius / 2, jaga minimal outerRadius / 2
 *    dan kembalikan perlahan menuju naturalRadius elemen dalam.
 */
export function concentricRadius(
  outerRadius: number,
  padding: number,
  borderWidth = 0,
  naturalRadius = outerRadius / 2,
): number {
  const raw = outerRadius - borderWidth - padding;
  const halfOuter = outerRadius / 2;
  if (raw >= halfOuter) return raw;
  const target = Math.max(halfOuter, naturalRadius);
  const progress = halfOuter > 0 ? Math.min(1, (halfOuter - raw) / halfOuter) : 1;
  return Math.round(halfOuter + (target - halfOuter) * progress);
}

/** Target sentuh minimum: 44pt iOS / 48dp Android. */
export const hitSlop = { top: 8, bottom: 8, left: 8, right: 8 } as const;
export const MIN_TOUCH = 48;

/** Lebar konten maksimum untuk tablet / layar besar (handoff: 560pt, di tengah). */
export const CONTENT_MAX_WIDTH = 560;
