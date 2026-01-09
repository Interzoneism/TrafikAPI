import { useApp } from '@/context/AppContext';
import { formatDistance, formatDuration } from '@/utils';
import './RouteInfo.css';

export function RouteInfo() {
  const { route } = useApp();

  if (!route) {
    return null;
  }

  return (
    <div className="route-info">
      <h3>Ruttdetaljer</h3>
      <div className="route-stats">
        <div className="stat">
          <span className="stat-value">{formatDistance(route.route.distance_m)}</span>
          <span className="stat-label">Avstånd</span>
        </div>
        <div className="stat">
          <span className="stat-value">{formatDuration(route.route.duration_s)}</span>
          <span className="stat-label">Restid</span>
        </div>
        <div className="stat">
          <span className="stat-value">{route.event_count}</span>
          <span className="stat-label">Händelser</span>
        </div>
      </div>
    </div>
  );
}
