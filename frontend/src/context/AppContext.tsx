import { createContext, useContext, useState, useCallback, type ReactNode } from 'react';
import type { RouteResponse, TrafficEvent, Location } from '@/types';

interface AppState {
  route: RouteResponse | null;
  isLoading: boolean;
  error: string | null;
  warning: string | null;
  selectedEvent: TrafficEvent | null;
}

interface AppContextValue extends AppState {
  setRoute: (route: RouteResponse | null) => void;
  setIsLoading: (loading: boolean) => void;
  setError: (error: string | null) => void;
  setWarning: (warning: string | null) => void;
  setSelectedEvent: (event: TrafficEvent | null) => void;
  clearMessages: () => void;
  originLocation: Location | null;
  destinationLocation: Location | null;
  setOriginLocation: (location: Location | null) => void;
  setDestinationLocation: (location: Location | null) => void;
}

const AppContext = createContext<AppContextValue | null>(null);

export function AppProvider({ children }: { children: ReactNode }) {
  const [route, setRoute] = useState<RouteResponse | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [warning, setWarning] = useState<string | null>(null);
  const [selectedEvent, setSelectedEvent] = useState<TrafficEvent | null>(null);
  const [originLocation, setOriginLocation] = useState<Location | null>(null);
  const [destinationLocation, setDestinationLocation] = useState<Location | null>(null);

  const clearMessages = useCallback(() => {
    setError(null);
    setWarning(null);
  }, []);

  return (
    <AppContext.Provider
      value={{
        route,
        isLoading,
        error,
        warning,
        selectedEvent,
        setRoute,
        setIsLoading,
        setError,
        setWarning,
        setSelectedEvent,
        clearMessages,
        originLocation,
        destinationLocation,
        setOriginLocation,
        setDestinationLocation,
      }}
    >
      {children}
    </AppContext.Provider>
  );
}

export function useApp() {
  const context = useContext(AppContext);
  if (!context) {
    throw new Error('useApp must be used within an AppProvider');
  }
  return context;
}
