/** Warna permukaan, teks, dan status untuk light mode AmbatuNourish. */
export const palette = {
  canvas: '#F6F5F0',
  neutralWhite: '#FFFFFF',
  neutralBlack: '#14221A',
  neutralYellowGray: '#EEEDE5',
  neutralGreenGray: '#E7EFE9',
  neutralOrangeGray: '#FAF0E6',
  brandGreen: '#1B5E3F',
  brandYellow: '#F2E5BC',
  stateError: '#B4232E',
  stateSuccess1: '#1B5E3F',
  stateSuccess2: '#E2EFE6',
} as const;

export const colors = {
  ...palette,
  labelPrimary: palette.neutralBlack,
  labelSecondary: '#4A5950',
  labelTertiary: '#5A6860',
  labelQuaternary: '#E2E0D6',
  borderStrong: '#8E9990',
  borderInput: '#C9C8BE',
  headerGreen: '#DFECE3',
  headerMint: '#ECF3EE',
  brandYellow55: '#FBF4DD',
  scrim: 'rgba(20, 34, 26, 0.44)',
  cameraSurface: 'rgba(255, 255, 255, 0.08)',
  cameraControl: 'rgba(255, 255, 255, 0.16)',
  onBrand: palette.neutralWhite,
} as const;

export type ColorToken = keyof typeof colors;
