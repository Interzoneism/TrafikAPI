import { RouteForm } from '@/components/RouteForm';
import { RouteInfo } from '@/components/RouteInfo';
import { EventsList } from '@/components/EventsList';
import { Messages } from '@/components/Messages';
import { RecentSearches } from '@/components/RecentSearches';
import './Sidebar.css';

export function Sidebar() {
  return (
    <aside className="sidebar">
      <header className="sidebar-header">
        <h1>🚗 TrafikAPI</h1>
        <p>Trafikinformation för din rutt</p>
      </header>

      <RouteForm />
      <RecentSearches />
      <RouteInfo />
      <Messages />
      <EventsList />
    </aside>
  );
}
