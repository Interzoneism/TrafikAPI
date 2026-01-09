import { useRef, useEffect, type KeyboardEvent } from 'react';
import { useAutocomplete } from '@/hooks/useAutocomplete';
import { formatPlaceType } from '@/utils';
import { addRecentSearch } from '@/services/recentSearches';
import type { Location, Suggestion } from '@/types';
import './Autocomplete.css';

interface AutocompleteInputProps {
  id: string;
  label: string;
  icon: string;
  placeholder?: string;
  value: string;
  selectedLocation: Location | null;
  onChange: (value: string) => void;
  onLocationSelect: (location: Location) => void;
}

export function AutocompleteInput({
  id,
  label,
  icon,
  placeholder = 'Sök adress, plats eller stad...',
  value,
  onChange,
  onLocationSelect,
}: AutocompleteInputProps) {
  const {
    query,
    setQuery,
    suggestions,
    isLoading,
    isOpen,
    setIsOpen,
    selectedIndex,
    setSelectedIndex,
    selectSuggestion,
    highlightNext,
    highlightPrev,
    close,
  } = useAutocomplete();

  const inputRef = useRef<HTMLInputElement>(null);
  const dropdownRef = useRef<HTMLUListElement>(null);

  // Sync external value with internal query
  useEffect(() => {
    if (value !== query) {
      setQuery(value);
    }
  }, [value]);

  // Sync internal query with external onChange
  useEffect(() => {
    if (query !== value) {
      onChange(query);
    }
  }, [query]);

  const handleSelect = (suggestion: Suggestion) => {
    selectSuggestion(suggestion);
    const location: Location = {
      lat: suggestion.lat,
      lng: suggestion.lng,
      name: suggestion.short_name,
      displayName: suggestion.display_name,
    };
    onLocationSelect(location);
    onChange(suggestion.short_name);

    // Save to recent searches
    addRecentSearch({
      text: suggestion.short_name,
      displayName: suggestion.display_name,
      lat: suggestion.lat,
      lng: suggestion.lng,
    });
  };

  const handleKeyDown = (e: KeyboardEvent<HTMLInputElement>) => {
    if (!isOpen) {
      if (e.key === 'ArrowDown' && query.length >= 2) {
        e.preventDefault();
        setIsOpen(true);
      }
      return;
    }

    switch (e.key) {
      case 'ArrowDown':
        e.preventDefault();
        highlightNext();
        break;
      case 'ArrowUp':
        e.preventDefault();
        highlightPrev();
        break;
      case 'Enter':
        e.preventDefault();
        if (selectedIndex >= 0 && suggestions[selectedIndex]) {
          handleSelect(suggestions[selectedIndex]);
        }
        break;
      case 'Escape':
        e.preventDefault();
        close();
        inputRef.current?.blur();
        break;
      case 'Tab':
        if (selectedIndex >= 0 && suggestions[selectedIndex]) {
          handleSelect(suggestions[selectedIndex]);
        }
        close();
        break;
    }
  };

  const highlightMatch = (text: string, search: string) => {
    if (!search) return text;
    const regex = new RegExp(`(${search.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')})`, 'gi');
    const parts = text.split(regex);
    return parts.map((part, i) =>
      regex.test(part) ? <strong key={i}>{part}</strong> : part
    );
  };

  return (
    <div className="form-group">
      <label htmlFor={id}>{label}</label>
      <div className={`autocomplete-container ${isLoading ? 'loading' : ''}`}>
        <input
          ref={inputRef}
          type="text"
          id={id}
          name={id}
          placeholder={placeholder}
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          onKeyDown={handleKeyDown}
          onFocus={() => suggestions.length > 0 && setIsOpen(true)}
          onBlur={() => setTimeout(() => close(), 150)}
          autoComplete="off"
          role="combobox"
          aria-expanded={isOpen}
          aria-autocomplete="list"
          aria-controls={`${id}-suggestions`}
          aria-activedescendant={selectedIndex >= 0 ? `${id}-option-${selectedIndex}` : undefined}
        />
        <span className="input-icon" aria-hidden="true">
          {icon}
        </span>
        <div className="autocomplete-spinner" aria-hidden="true" />

        <ul
          ref={dropdownRef}
          id={`${id}-suggestions`}
          className={`autocomplete-dropdown ${isOpen ? 'visible' : ''}`}
          role="listbox"
          aria-label={`Förslag för ${label.toLowerCase()}`}
        >
          {suggestions.length === 0 && isOpen && !isLoading ? (
            <li className="no-results" role="option">
              <span className="suggestion-icon">🔍</span>
              <span>Inga resultat hittades</span>
            </li>
          ) : (
            suggestions.map((suggestion, index) => (
              <li
                key={`${suggestion.lat}-${suggestion.lng}-${index}`}
                id={`${id}-option-${index}`}
                role="option"
                aria-selected={index === selectedIndex}
                className={index === selectedIndex ? 'highlighted' : ''}
                onClick={() => handleSelect(suggestion)}
                onMouseEnter={() => setSelectedIndex(index)}
              >
                <span className="suggestion-icon">{suggestion.icon}</span>
                <div className="suggestion-content">
                  <div className="suggestion-main">
                    {highlightMatch(suggestion.short_name, query)}
                  </div>
                  <div className="suggestion-secondary">{suggestion.display_name}</div>
                </div>
                <span className="suggestion-type">{formatPlaceType(suggestion.place_type)}</span>
              </li>
            ))
          )}
        </ul>
      </div>
    </div>
  );
}
