// Location types
export interface Location {
  lat: number;
  lng: number;
  name?: string;
  displayName?: string;
}

export interface Suggestion {
  display_name: string;
  short_name: string;
  lat: number;
  lng: number;
  icon: string;
  place_type: string;
}

export interface AutocompleteResponse {
  suggestions: Suggestion[];
}

// Route types
export interface Coordinate {
  lat: number;
  lng: number;
}

export interface RouteInfo {
  coordinates: Coordinate[];
  distance_m: number;
  duration_s: number;
}

export interface EventLocation {
  lat: number;
  lng: number;
}

export interface TrafficEvent {
  id: string;
  title: string;
  description?: string;
  event_type: EventType;
  location: EventLocation;
  location_text?: string;
  road_number?: string;
}

export type EventType = 
  | 'accident'
  | 'roadwork'
  | 'obstruction'
  | 'weather'
  | 'road_condition'
  | 'traffic_message'
  | 'other';

export interface RouteResponse {
  origin: Location;
  destination: Location;
  origin_name?: string;
  destination_name?: string;
  route: RouteInfo;
  events: TrafficEvent[];
  event_count: number;
}

// Health check
export interface HealthResponse {
  status: string;
  trafikverket_key_configured: boolean;
}

// Recent search
export interface RecentSearch {
  text: string;
  displayName: string;
  lat: number;
  lng: number;
}
