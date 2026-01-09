import { useState, useEffect, useRef, useCallback } from 'react';
import { fetchSuggestions } from '@/services/api';
import type { Suggestion, Location } from '@/types';

interface UseAutocompleteOptions {
  minChars?: number;
  debounceMs?: number;
  maxResults?: number;
}

export function useAutocomplete(options: UseAutocompleteOptions = {}) {
  const { minChars = 2, debounceMs = 250, maxResults = 6 } = options;

  const [query, setQuery] = useState('');
  const [suggestions, setSuggestions] = useState<Suggestion[]>([]);
  const [isLoading, setIsLoading] = useState(false);
  const [isOpen, setIsOpen] = useState(false);
  const [selectedIndex, setSelectedIndex] = useState(-1);
  const [selectedLocation, setSelectedLocation] = useState<Location | null>(null);

  const abortControllerRef = useRef<AbortController | null>(null);
  const debounceTimerRef = useRef<number | null>(null);
  const justSelectedRef = useRef(false);

  const search = useCallback(
    async (searchQuery: string) => {
      // Cancel previous request
      if (abortControllerRef.current) {
        abortControllerRef.current.abort();
      }

      abortControllerRef.current = new AbortController();
      setIsLoading(true);

      try {
        const data = await fetchSuggestions(
          searchQuery,
          maxResults,
          abortControllerRef.current.signal
        );
        setSuggestions(data.suggestions || []);
        setIsOpen(true);
        setSelectedIndex(-1);
      } catch (error) {
        if (error instanceof Error && error.name !== 'AbortError') {
          console.error('Autocomplete error:', error);
          setSuggestions([]);
        }
      } finally {
        setIsLoading(false);
      }
    },
    [maxResults]
  );

  useEffect(() => {
    // Clear selected location when query changes
    setSelectedLocation(null);

    // Clear previous timer
    if (debounceTimerRef.current) {
      clearTimeout(debounceTimerRef.current);
    }

    // Don't search if we just selected a suggestion
    if (justSelectedRef.current) {
      justSelectedRef.current = false;
      return;
    }

    // Check minimum characters
    if (query.length < minChars) {
      setSuggestions([]);
      setIsOpen(false);
      return;
    }

    // Debounce the search
    debounceTimerRef.current = window.setTimeout(() => {
      search(query);
    }, debounceMs);

    return () => {
      if (debounceTimerRef.current) {
        clearTimeout(debounceTimerRef.current);
      }
    };
  }, [query, minChars, debounceMs, search]);

  const selectSuggestion = useCallback((suggestion: Suggestion) => {
    justSelectedRef.current = true;
    setQuery(suggestion.short_name);
    setSelectedLocation({
      lat: suggestion.lat,
      lng: suggestion.lng,
      name: suggestion.short_name,
      displayName: suggestion.display_name,
    });
    setSuggestions([]);
    setIsOpen(false);
    setSelectedIndex(-1);
  }, []);

  const highlightNext = useCallback(() => {
    const max = suggestions.length - 1;
    setSelectedIndex((prev) => (prev < max ? prev + 1 : 0));
  }, [suggestions.length]);

  const highlightPrev = useCallback(() => {
    const max = suggestions.length - 1;
    setSelectedIndex((prev) => (prev > 0 ? prev - 1 : max));
  }, [suggestions.length]);

  const close = useCallback(() => {
    setIsOpen(false);
    setSelectedIndex(-1);
  }, []);

  const clear = useCallback(() => {
    setQuery('');
    setSelectedLocation(null);
    setSuggestions([]);
    setIsOpen(false);
  }, []);

  return {
    query,
    setQuery,
    suggestions,
    isLoading,
    isOpen,
    setIsOpen,
    selectedIndex,
    setSelectedIndex,
    selectedLocation,
    setSelectedLocation,
    selectSuggestion,
    highlightNext,
    highlightPrev,
    close,
    clear,
  };
}
