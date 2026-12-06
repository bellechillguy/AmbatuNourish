import type { TextStyle } from 'react-native';

/** Lora untuk judul utama yang berkarakter editorial. Public Sans untuk kontrol, isi, dan angka. */
export const fontFamily = {
  display: 'Lora_600SemiBold',
  displayMedium: 'Lora_500Medium',
  regular: 'PublicSans_400Regular',
  medium: 'PublicSans_500Medium',
  semibold: 'PublicSans_600SemiBold',
  bold: 'PublicSans_700Bold',
  italic: 'PublicSans_400Regular_Italic',
} as const;

const style = (family: string, size: number, lineHeight: number, letterSpacing = 0): TextStyle => ({
  fontFamily: family,
  fontSize: size,
  lineHeight,
  letterSpacing,
});

export const typography = {
  display: style(fontFamily.display, 36, 44, -0.45),
  largeTitle: style(fontFamily.display, 30, 38, -0.25),
  title1: style(fontFamily.display, 26, 34, -0.15),
  title2: style(fontFamily.bold, 20, 27, -0.15),
  figure: { ...style(fontFamily.semibold, 30, 36, -0.3), fontVariant: ['tabular-nums'] } as TextStyle,
  title3: style(fontFamily.regular, 19, 26),
  title3Emphasized: style(fontFamily.semibold, 19, 26),
  headline: style(fontFamily.semibold, 16, 23),
  headlineRegular: style(fontFamily.regular, 16, 23),
  body: style(fontFamily.regular, 16, 24),
  bodyEmphasized: style(fontFamily.semibold, 16, 24),
  callout: style(fontFamily.regular, 16, 23),
  subheadline: style(fontFamily.regular, 15, 22),
  subheadlineEmphasized: style(fontFamily.semibold, 15, 21),
  subheadlineItalic: style(fontFamily.italic, 15, 22),
  footnote: style(fontFamily.regular, 14, 20),
  footnoteEmphasized: style(fontFamily.semibold, 14, 20),
  footnoteItalic: style(fontFamily.italic, 14, 20),
  caption1: style(fontFamily.medium, 13, 18),
  caption1Emphasized: style(fontFamily.semibold, 13, 18),
  caption1Italic: style(fontFamily.italic, 13, 18),
  caption2: style(fontFamily.medium, 12, 16),
  caption2Emphasized: style(fontFamily.semibold, 12, 16),
} as const;

export type TypographyVariant = keyof typeof typography;
