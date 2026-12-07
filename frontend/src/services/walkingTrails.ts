import { request } from '../shared/api/ApiService';

export interface TrailStop {
  id: string;
  placeName: string;
  latitude: number;
  longitude: number;
  foodIds: string[];
}

export interface WalkingTrail {
  id: string;
  title: string;
  area: string;
  distanceM: number;
  stops: TrailStop[];
}

export const walkingTrailsService = {
  search(area: string, limit = 20): Promise<WalkingTrail[]> {
    return request('/walking-trails', { query: { area, limit } });
  },
  detail(id: string): Promise<WalkingTrail> {
    return request(`/walking-trails/${encodeURIComponent(id)}`);
  },
};
