import { useState, useEffect } from 'react';
import {
  getRecentSearches,
  clearRecentSearches,
} from '@/services/recentSearches';
import type { RecentSearch } from '@/types';
import './RecentSearches.css';

interface RecentSearchesProps {
  onSelect?: (search: RecentSearch) => void;
}

export function RecentSearches({ onSelect }: RecentSearchesProps) {
  const [searches, setSearches] = useState<RecentSearch[]>([]);

  useEffect(() => {
    setSearches(getRecentSearches());
  }, []);

  const handleClear = () => {
    clearRecentSearches();
    setSearches([]);
  };

  const handleSelect = (search: RecentSearch) => {
    if (onSelect) {
      onSelect(search);
    }
  };

  if (searches.length === 0) {
    return null;
  }

  return (
    <div className="recent-searches">
      <h4>Senaste sökningar</h4>
      <ul>
        {searches.map((search, index) => (
          <li
            key={`${search.text}-${index}`}
            onClick={() => handleSelect(search)}
            title={search.displayName}
          >
            {search.text}
          </li>
        ))}
      </ul>
      <button type="button" className="clear-recent-btn" onClick={handleClear}>
        Rensa historik
      </button>
    </div>
  );
}
