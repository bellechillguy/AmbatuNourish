import { concentricRadius, radius, spacing } from '../shared/theme';

describe('concentricRadius', () => {
  it('subtracts padding from outer radius so arcs share the same center', () => {
    expect(concentricRadius(12, 4)).toBe(8);
    expect(concentricRadius(radius.field, 3)).toBe(9);
    expect(concentricRadius(16, 3)).toBe(13);
  });

  it('subtracts outer border width as well as padding', () => {
    expect(concentricRadius(12, 4, 1)).toBe(7);
  });

  it('keeps inner radius at least half of outer radius and eases back to natural radius on wide padding', () => {
    expect(concentricRadius(radius.sheet, spacing.xl, 0, radius.surface)).toBe(radius.surface);
    expect(concentricRadius(radius.sheet, spacing.screen, 0, radius.surface)).toBe(13);
    expect(concentricRadius(radius.surface, spacing.l, 1, radius.surface)).toBe(radius.surface);
    expect(concentricRadius(radius.surface, spacing.m, 0, radius.chip)).toBe(radius.surface / 2);
  });
});
