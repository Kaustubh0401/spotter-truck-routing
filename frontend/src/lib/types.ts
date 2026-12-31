export interface Checkpoint {
  lat: number;
  lon: number;
  distance_mi: number;
  eta: string;
  wind_mph: number;
  rain_in_per_hr: number;
  snow_in_per_hr: number;
  risk_level: number; // 0 Low .. 4 No Travel
  reason: string;
}

export interface RouteSummary {
  severe_miles: number;
  high_miles: number;
  no_travel_miles: number;
  average_risk: number;
  worst_level: number;
}

export interface RouteOption {
  id: number;
  label: string;
  distance_mi: number;
  duration_min: number;
  eta: string;
  geometry: [number, number][];
  checkpoints: Checkpoint[];
  summary: RouteSummary;
}

export interface HeatPoint {
  lat: number;
  lon: number;
  scores: number[]; // 49 values, departure +0h .. +48h
}

export interface Plan {
  origin: { name: string; lat: number; lon: number };
  destination: { name: string; lat: number; lon: number };
  departure: string;
  load_lb: number;
  spacing_mi: number;
  routes: RouteOption[];
  recommended_route_id: number;
  recommendation_reason: string;
  heatmap: { start: string; hours: number; points: HeatPoint[] };
}

export interface PlanRequest {
  origin: string;
  destination: string;
  departure: string; // ISO string
  load_lb: number;
  spacing_mi: number;
}

export const RISK_NAMES = ["Low", "Moderate", "High", "Severe", "No Travel"];
export const RISK_COLORS = ["#2e7d32", "#c49002", "#e65100", "#b71c1c", "#4a148c"];
export const ROUTE_COLORS = ["#14509e", "#0e7a6d", "#8a5a12"];
