import { useState } from 'react';
import { AutocompleteInput } from '@/components/Autocomplete';
import { useApp } from '@/context/AppContext';
import { fetchRoute, fetchHealth } from '@/services/api';
import type { Location } from '@/types';
import './RouteForm.css';

export function RouteForm() {
  const {
    setRoute,
    setIsLoading,
    setError,
    setWarning,
    clearMessages,
    isLoading,
    originLocation,
    destinationLocation,
    setOriginLocation,
    setDestinationLocation,
  } = useApp();

  const [originValue, setOriginValue] = useState('');
  const [destinationValue, setDestinationValue] = useState('');

  const handleSwap = () => {
    // Swap values
    const tempValue = originValue;
    setOriginValue(destinationValue);
    setDestinationValue(tempValue);

    // Swap locations
    const tempLocation = originLocation;
    setOriginLocation(destinationLocation);
    setDestinationLocation(tempLocation);
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    clearMessages();

    const origin = originValue.trim();
    const destination = destinationValue.trim();

    if (!origin || !destination) {
      setError('Ange både start och destination');
      return;
    }

    setIsLoading(true);

    try {
      const data = await fetchRoute(origin, destination);
      setRoute(data);

      // Check if there's a warning about API key
      if (data.event_count === 0) {
        try {
          const healthData = await fetchHealth();
          if (!healthData.trafikverket_key_configured) {
            setWarning(
              '⚠️ Ingen Trafikverket API-nyckel konfigurerad. Trafikhändelser visas inte. Ange TRAFIKVERKET_API_KEY i din .env-fil.'
            );
          }
        } catch {
          // Ignore health check errors
        }
      }
    } catch (error) {
      console.error('Error fetching route:', error);
      setError(error instanceof Error ? error.message : 'Failed to calculate route');
    } finally {
      setIsLoading(false);
    }
  };

  const handleOriginSelect = (location: Location) => {
    setOriginLocation(location);
  };

  const handleDestinationSelect = (location: Location) => {
    setDestinationLocation(location);
  };

  return (
    <form className="route-form" onSubmit={handleSubmit} autoComplete="off">
      <AutocompleteInput
        id="origin"
        label="Från"
        icon="📍"
        value={originValue}
        selectedLocation={originLocation}
        onChange={setOriginValue}
        onLocationSelect={handleOriginSelect}
      />

      <button
        type="button"
        className="swap-button"
        onClick={handleSwap}
        aria-label="Byt start och destination"
      >
        <span aria-hidden="true">⇅</span>
      </button>

      <AutocompleteInput
        id="destination"
        label="Till"
        icon="🏁"
        value={destinationValue}
        selectedLocation={destinationLocation}
        onChange={setDestinationValue}
        onLocationSelect={handleDestinationSelect}
      />

      <button type="submit" disabled={isLoading}>
        <span className="btn-text">{isLoading ? 'Söker...' : 'Hitta rutt'}</span>
      </button>
    </form>
  );
}
