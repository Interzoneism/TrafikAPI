import type { AutocompleteResponse, RouteResponse, HealthResponse } from '@/types';

const API_BASE = '/api';

export async function fetchSuggestions(
  query: string,
  limit: number = 6,
  signal?: AbortSignal
): Promise<AutocompleteResponse> {
  const response = await fetch(
    `${API_BASE}/autocomplete?q=${encodeURIComponent(query)}&limit=${limit}`,
    { signal }
  );

  if (!response.ok) {
    throw new Error('Failed to fetch suggestions');
  }

  return response.json();
}

export async function fetchRoute(origin: string, destination: string): Promise<RouteResponse> {
  const response = await fetch(`${API_BASE}/route`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({ origin, destination }),
  });

  if (!response.ok) {
    const data = await response.json();
    throw new Error(data.detail || 'Failed to calculate route');
  }

  return response.json();
}

export async function fetchHealth(): Promise<HealthResponse> {
  const response = await fetch(`${API_BASE}/health`);
  
  if (!response.ok) {
    throw new Error('Failed to fetch health status');
  }
  
  return response.json();
}
