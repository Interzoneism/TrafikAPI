import type { AutocompleteResponse, RouteResponse, HealthResponse } from '@/types';

const API_BASE = '/api';

// Default timeouts in milliseconds
const TIMEOUTS = {
  autocomplete: 5000,   // 5 seconds for quick autocomplete
  route: 30000,         // 30 seconds for route calculation
  health: 5000,         // 5 seconds for health check
};

/**
 * Create an AbortSignal that times out after the specified milliseconds.
 * Combines with an optional external signal for cancellation.
 */
function createTimeoutSignal(timeoutMs: number, externalSignal?: AbortSignal): AbortSignal {
  const controller = new AbortController();
  
  const timeoutId = setTimeout(() => {
    controller.abort(new Error(`Request timed out after ${timeoutMs}ms`));
  }, timeoutMs);
  
  // If external signal aborts, abort our controller too
  if (externalSignal) {
    externalSignal.addEventListener('abort', () => {
      clearTimeout(timeoutId);
      controller.abort(externalSignal.reason);
    });
  }
  
  // Clean up timeout when request completes
  controller.signal.addEventListener('abort', () => clearTimeout(timeoutId));
  
  return controller.signal;
}

export async function fetchSuggestions(
  query: string,
  limit: number = 6,
  signal?: AbortSignal
): Promise<AutocompleteResponse> {
  const timeoutSignal = createTimeoutSignal(TIMEOUTS.autocomplete, signal);
  
  const response = await fetch(
    `${API_BASE}/autocomplete?q=${encodeURIComponent(query)}&limit=${limit}`,
    { signal: timeoutSignal }
  );

  if (!response.ok) {
    throw new Error('Failed to fetch suggestions');
  }

  return response.json();
}

export async function fetchRoute(origin: string, destination: string): Promise<RouteResponse> {
  const timeoutSignal = createTimeoutSignal(TIMEOUTS.route);
  
  const response = await fetch(`${API_BASE}/route`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({ origin, destination }),
    signal: timeoutSignal,
  });

  if (!response.ok) {
    const data = await response.json();
    throw new Error(data.detail || 'Failed to calculate route');
  }

  return response.json();
}

export async function fetchHealth(): Promise<HealthResponse> {
  const timeoutSignal = createTimeoutSignal(TIMEOUTS.health);
  
  const response = await fetch(`${API_BASE}/health`, {
    signal: timeoutSignal,
  });
  
  if (!response.ok) {
    throw new Error('Failed to fetch health status');
  }
  
  return response.json();
}
