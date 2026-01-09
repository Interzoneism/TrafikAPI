import type { RecentSearch } from '@/types';

const STORAGE_KEY = 'trafikapi_recent_searches';
const MAX_ITEMS = 5;

export function getRecentSearches(): RecentSearch[] {
  try {
    const data = localStorage.getItem(STORAGE_KEY);
    return data ? JSON.parse(data) : [];
  } catch {
    return [];
  }
}

export function addRecentSearch(item: RecentSearch): void {
  const searches = getRecentSearches();
  
  // Remove duplicate
  const filtered = searches.filter(
    (s) => s.text !== item.text || s.lat !== item.lat
  );
  
  // Add to front
  filtered.unshift(item);
  
  // Limit size
  const limited = filtered.slice(0, MAX_ITEMS);
  
  localStorage.setItem(STORAGE_KEY, JSON.stringify(limited));
}

export function clearRecentSearches(): void {
  localStorage.removeItem(STORAGE_KEY);
}
