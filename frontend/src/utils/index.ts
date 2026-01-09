import type { EventType } from '@/types';

export const eventStyles: Record<EventType | 'other', { color: string; icon: string }> = {
  accident: { color: '#c62828', icon: '🚨' },
  roadwork: { color: '#f57c00', icon: '🚧' },
  obstruction: { color: '#7b1fa2', icon: '⚠️' },
  weather: { color: '#0288d1', icon: '🌧️' },
  road_condition: { color: '#00796b', icon: '🛣️' },
  traffic_message: { color: '#1976d2', icon: 'ℹ️' },
  other: { color: '#757575', icon: '📍' },
};

export function formatDistance(meters: number): string {
  if (meters >= 1000) {
    return (meters / 1000).toFixed(1) + ' km';
  }
  return Math.round(meters) + ' m';
}

export function formatDuration(seconds: number): string {
  const hours = Math.floor(seconds / 3600);
  const minutes = Math.round((seconds % 3600) / 60);

  if (hours > 0) {
    return `${hours}h ${minutes}m`;
  }
  return `${minutes} min`;
}

export function truncateText(text: string, maxLength: number): string {
  if (text.length <= maxLength) return text;
  return text.substring(0, maxLength) + '...';
}

export function formatPlaceType(type: string): string {
  const typeLabels: Record<string, string> = {
    city: 'stad',
    town: 'tätort',
    village: 'by',
    suburb: 'stadsdel',
    road: 'väg',
    house: 'adress',
    railway: 'station',
    station: 'station',
    municipality: 'kommun',
    county: 'län',
  };
  return typeLabels[type] || type;
}
