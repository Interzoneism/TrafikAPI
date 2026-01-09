import { useEffect, useRef, useCallback } from 'react';
import L from 'leaflet';
import { useApp } from '@/context/AppContext';
import { eventStyles } from '@/utils';
import type { EventType } from '@/types';
import './Map.css';

export function MapView() {
  const { route, selectedEvent, setSelectedEvent } = useApp();

  const mapRef = useRef<L.Map | null>(null);
  const mapContainerRef = useRef<HTMLDivElement>(null);
  const routeLayerRef = useRef<L.Polyline | null>(null);
  const markersLayerRef = useRef<L.LayerGroup | null>(null);
  const originMarkerRef = useRef<L.Marker | null>(null);
  const destinationMarkerRef = useRef<L.Marker | null>(null);
  const eventMarkersRef = useRef<globalThis.Map<string, L.Marker>>(new globalThis.Map());

  // Create custom event icon
  const createEventIcon = useCallback((eventType: EventType) => {
    const style = eventStyles[eventType] || eventStyles.other;
    return L.divIcon({
      className: 'event-marker',
      html: `<div style="
        background: ${style.color};
        width: 30px;
        height: 30px;
        border-radius: 50%;
        display: flex;
        align-items: center;
        justify-content: center;
        font-size: 16px;
        box-shadow: 0 2px 5px rgba(0,0,0,0.3);
        border: 2px solid white;
      ">${style.icon}</div>`,
      iconSize: [30, 30],
      iconAnchor: [15, 15],
      popupAnchor: [0, -15],
    });
  }, []);

  // Clear map layers
  const clearMap = useCallback(() => {
    if (routeLayerRef.current && mapRef.current) {
      mapRef.current.removeLayer(routeLayerRef.current);
      routeLayerRef.current = null;
    }
    if (markersLayerRef.current) {
      markersLayerRef.current.clearLayers();
    }
    if (originMarkerRef.current && mapRef.current) {
      mapRef.current.removeLayer(originMarkerRef.current);
      originMarkerRef.current = null;
    }
    if (destinationMarkerRef.current && mapRef.current) {
      mapRef.current.removeLayer(destinationMarkerRef.current);
      destinationMarkerRef.current = null;
    }
    eventMarkersRef.current.clear();
  }, []);

  // Initialize map
  useEffect(() => {
    if (!mapContainerRef.current || mapRef.current) return;

    // Initialize the Leaflet map
    mapRef.current = L.map(mapContainerRef.current).setView([59.33, 18.07], 7);

    // Add OpenStreetMap tiles
    L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
      maxZoom: 19,
      attribution:
        '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
    }).addTo(mapRef.current);

    // Initialize markers layer
    markersLayerRef.current = L.layerGroup().addTo(mapRef.current);

    return () => {
      if (mapRef.current) {
        mapRef.current.remove();
        mapRef.current = null;
      }
    };
  }, []);

  // Display route when it changes
  useEffect(() => {
    if (!mapRef.current || !route) return;

    clearMap();

    const map = mapRef.current;

    // Extract coordinates for polyline
    const coordinates: L.LatLngExpression[] = route.route.coordinates.map((c) => [
      c.lat,
      c.lng,
    ]);

    // Draw route polyline
    routeLayerRef.current = L.polyline(coordinates, {
      color: '#1e88e5',
      weight: 5,
      opacity: 0.8,
    }).addTo(map);

    // Add origin marker
    originMarkerRef.current = L.marker([route.origin.lat, route.origin.lng], {
      icon: L.divIcon({
        className: 'origin-marker',
        html: `<div style="
          background: #4caf50;
          width: 20px;
          height: 20px;
          border-radius: 50%;
          border: 3px solid white;
          box-shadow: 0 2px 5px rgba(0,0,0,0.3);
        "></div>`,
        iconSize: [20, 20],
        iconAnchor: [10, 10],
      }),
    }).addTo(map);

    if (route.origin_name) {
      originMarkerRef.current.bindPopup(`<strong>Start:</strong><br>${route.origin_name}`);
    }

    // Add destination marker
    destinationMarkerRef.current = L.marker(
      [route.destination.lat, route.destination.lng],
      {
        icon: L.divIcon({
          className: 'destination-marker',
          html: `<div style="
          background: #f44336;
          width: 20px;
          height: 20px;
          border-radius: 50%;
          border: 3px solid white;
          box-shadow: 0 2px 5px rgba(0,0,0,0.3);
        "></div>`,
          iconSize: [20, 20],
          iconAnchor: [10, 10],
        }),
      }
    ).addTo(map);

    if (route.destination_name) {
      destinationMarkerRef.current.bindPopup(
        `<strong>Destination:</strong><br>${route.destination_name}`
      );
    }

    // Add event markers
    route.events.forEach((event) => {
      if (!markersLayerRef.current) return;

      const marker = L.marker([event.location.lat, event.location.lng], {
        icon: createEventIcon(event.event_type),
      }).addTo(markersLayerRef.current);

      const popupContent = `
        <div class="popup-title">${event.title}</div>
        <div class="popup-type">${event.event_type.replace('_', ' ')}</div>
        ${event.description ? `<div class="popup-description">${event.description}</div>` : ''}
        ${event.location_text ? `<div class="popup-location">${event.location_text}</div>` : ''}
      `;
      marker.bindPopup(popupContent, { maxWidth: 300 });

      eventMarkersRef.current.set(event.id, marker);
    });

    // Fit map to route bounds
    const bounds = routeLayerRef.current.getBounds();
    map.fitBounds(bounds, { padding: [50, 50] });
  }, [route, clearMap, createEventIcon]);

  // Handle selected event changes
  useEffect(() => {
    if (!mapRef.current || !selectedEvent) return;

    const marker = eventMarkersRef.current.get(selectedEvent.id);
    if (marker) {
      mapRef.current.setView(marker.getLatLng(), 13);
      marker.openPopup();
      // Clear selection after zooming
      setTimeout(() => setSelectedEvent(null), 100);
    }
  }, [selectedEvent, setSelectedEvent]);

  return (
    <main className="map-container">
      <div id="map" ref={mapContainerRef} />
    </main>
  );
}
