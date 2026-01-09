import { useEffect } from 'react';
import { AppProvider, useApp } from '@/context/AppContext';
import { Sidebar } from '@/components/Sidebar';
import { MapView } from '@/components/Map';
import { fetchHealth } from '@/services/api';
import './App.css';

function AppContent() {
  const { setWarning } = useApp();

  // Check API health on load
  useEffect(() => {
    const checkHealth = async () => {
      try {
        const data = await fetchHealth();
        if (!data.trafikverket_key_configured) {
          setWarning(
            '⚠️ Trafikverket API-nyckel är inte konfigurerad. Ange TRAFIKVERKET_API_KEY i din .env-fil för att se trafikhändelser.'
          );
        }
      } catch (error) {
        console.warn('Could not check API health:', error);
      }
    };

    checkHealth();
  }, [setWarning]);

  return (
    <div className="app-container">
      <Sidebar />
      <MapView />
      
      {/* Screen reader announcements */}
      <div id="sr-announcements" className="sr-only" role="status" aria-live="polite" />
    </div>
  );
}

function App() {
  return (
    <AppProvider>
      <AppContent />
    </AppProvider>
  );
}

export default App;
