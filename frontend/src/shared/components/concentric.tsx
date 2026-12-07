import React, { createContext, useContext, type ReactNode } from 'react';

import { concentricRadius } from '../theme';

interface SurfaceMetrics {
  radius: number;
  padding: number;
  borderWidth?: number;
}

const SurfaceRadiusContext = createContext<Required<SurfaceMetrics> | null>(null);

export function SurfaceRadiusProvider({
  radius,
  padding,
  borderWidth = 0,
  children,
}: SurfaceMetrics & { children: ReactNode }) {
  return (
    <SurfaceRadiusContext.Provider value={{ radius, padding, borderWidth }}>
      {children}
    </SurfaceRadiusContext.Provider>
  );
}

export function useConcentricRadius(naturalRadius: number): number {
  const surface = useContext(SurfaceRadiusContext);
  if (!surface) return naturalRadius;
  return concentricRadius(surface.radius, surface.padding, surface.borderWidth, naturalRadius);
}
