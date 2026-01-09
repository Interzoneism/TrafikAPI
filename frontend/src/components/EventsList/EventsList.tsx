import { useApp } from '@/context/AppContext';
import { eventStyles, truncateText } from '@/utils';
import type { TrafficEvent } from '@/types';
import './EventsList.css';

export function EventsList() {
  const { route, setSelectedEvent } = useApp();

  const events = route?.events || [];

  const handleEventClick = (event: TrafficEvent) => {
    setSelectedEvent(event);
  };

  return (
    <div className="events-container">
      <h3>Trafikhändelser</h3>
      <ul className="events-list">
        {events.length === 0 ? (
          <li className="no-events">
            {route ? 'No traffic events on this route' : 'Ange en rutt för att se trafikhändelser'}
          </li>
        ) : (
          events.map((event) => {
            const style = eventStyles[event.event_type] || eventStyles.other;
            return (
              <li
                key={event.id}
                className="event-item"
                data-type={event.event_type}
                onClick={() => handleEventClick(event)}
              >
                <div className="event-title">
                  <span>{style.icon}</span>
                  <span>{event.title}</span>
                  <span className="event-type-badge">
                    {event.event_type.replace('_', ' ')}
                  </span>
                </div>
                {event.description && (
                  <div className="event-description">
                    {truncateText(event.description, 100)}
                  </div>
                )}
                {event.road_number && (
                  <div className="event-location">Road {event.road_number}</div>
                )}
              </li>
            );
          })
        )}
      </ul>
    </div>
  );
}
