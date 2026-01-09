// TrafikAPI Frontend Application - Modern 2025 Design

// ============================================================================
// AUTOCOMPLETE MODULE
// ============================================================================

class Autocomplete {
    constructor(inputElement, options = {}) {
        this.input = inputElement;
        this.options = {
            minChars: 2,
            debounceMs: 250,
            maxResults: 6,
            onSelect: null,
            ...options
        };
        
        this.dropdown = document.getElementById(`${this.input.id}-suggestions`);
        this.container = this.input.closest('.autocomplete-container');
        this.selectedIndex = -1;
        this.suggestions = [];
        this.abortController = null;
        this.debounceTimer = null;
        this.selectedLocation = null; // Store the selected location data
        
        this.init();
    }
    
    init() {
        // Input events
        this.input.addEventListener('input', (e) => this.handleInput(e));
        this.input.addEventListener('keydown', (e) => this.handleKeydown(e));
        this.input.addEventListener('focus', () => this.handleFocus());
        this.input.addEventListener('blur', () => this.handleBlur());
        
        // Click outside to close
        document.addEventListener('click', (e) => {
            if (!this.container.contains(e.target)) {
                this.close();
            }
        });
    }
    
    handleInput(e) {
        const query = e.target.value.trim();
        this.selectedLocation = null; // Clear selected location on new input
        
        // Clear previous timer
        if (this.debounceTimer) {
            clearTimeout(this.debounceTimer);
        }
        
        // Check minimum characters
        if (query.length < this.options.minChars) {
            this.close();
            return;
        }
        
        // Debounce the search
        this.debounceTimer = setTimeout(() => {
            this.search(query);
        }, this.options.debounceMs);
    }
    
    handleKeydown(e) {
        if (!this.isOpen()) {
            if (e.key === 'ArrowDown' && this.input.value.length >= this.options.minChars) {
                e.preventDefault();
                this.search(this.input.value.trim());
            }
            return;
        }
        
        switch (e.key) {
            case 'ArrowDown':
                e.preventDefault();
                this.highlightNext();
                break;
            case 'ArrowUp':
                e.preventDefault();
                this.highlightPrev();
                break;
            case 'Enter':
                e.preventDefault();
                if (this.selectedIndex >= 0) {
                    this.selectItem(this.selectedIndex);
                }
                break;
            case 'Escape':
                e.preventDefault();
                this.close();
                this.input.blur();
                break;
            case 'Tab':
                if (this.selectedIndex >= 0) {
                    this.selectItem(this.selectedIndex);
                }
                this.close();
                break;
        }
    }
    
    handleFocus() {
        // Show dropdown if we have cached suggestions
        if (this.suggestions.length > 0 && this.input.value.length >= this.options.minChars) {
            this.open();
        }
    }
    
    handleBlur() {
        // Delay close to allow click on suggestion
        setTimeout(() => {
            if (!this.container.contains(document.activeElement)) {
                this.close();
            }
        }, 150);
    }
    
    async search(query) {
        // Cancel previous request
        if (this.abortController) {
            this.abortController.abort();
        }
        
        this.abortController = new AbortController();
        this.setLoading(true);
        
        try {
            const response = await fetch(
                `/api/autocomplete?q=${encodeURIComponent(query)}&limit=${this.options.maxResults}`,
                { signal: this.abortController.signal }
            );
            
            if (!response.ok) throw new Error('Search failed');
            
            const data = await response.json();
            this.suggestions = data.suggestions || [];
            this.renderSuggestions();
            
        } catch (error) {
            if (error.name !== 'AbortError') {
                console.error('Autocomplete error:', error);
                this.suggestions = [];
                this.renderNoResults();
            }
        } finally {
            this.setLoading(false);
        }
    }
    
    renderSuggestions() {
        this.dropdown.innerHTML = '';
        this.selectedIndex = -1;
        
        if (this.suggestions.length === 0) {
            this.renderNoResults();
            return;
        }
        
        this.suggestions.forEach((suggestion, index) => {
            const li = document.createElement('li');
            li.setAttribute('role', 'option');
            li.setAttribute('id', `${this.input.id}-option-${index}`);
            li.setAttribute('aria-selected', 'false');
            li.dataset.index = index;
            
            li.innerHTML = `
                <span class="suggestion-icon">${suggestion.icon}</span>
                <div class="suggestion-content">
                    <div class="suggestion-main">${this.highlightMatch(suggestion.short_name, this.input.value)}</div>
                    <div class="suggestion-secondary">${suggestion.display_name}</div>
                </div>
                <span class="suggestion-type">${this.formatType(suggestion.place_type)}</span>
            `;
            
            li.addEventListener('click', () => this.selectItem(index));
            li.addEventListener('mouseenter', () => this.highlightItem(index));
            
            this.dropdown.appendChild(li);
        });
        
        this.open();
        this.announceResults(this.suggestions.length);
    }
    
    renderNoResults() {
        this.dropdown.innerHTML = `
            <li class="no-results" role="option">
                <span class="suggestion-icon">🔍</span>
                <span>Inga resultat hittades</span>
            </li>
        `;
        this.open();
        this.announceResults(0);
    }
    
    highlightMatch(text, query) {
        if (!query) return text;
        const regex = new RegExp(`(${this.escapeRegex(query)})`, 'gi');
        return text.replace(regex, '<strong>$1</strong>');
    }
    
    escapeRegex(string) {
        return string.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
    }
    
    formatType(type) {
        const typeLabels = {
            'city': 'stad',
            'town': 'tätort',
            'village': 'by',
            'suburb': 'stadsdel',
            'road': 'väg',
            'house': 'adress',
            'railway': 'station',
            'station': 'station',
            'municipality': 'kommun',
            'county': 'län',
        };
        return typeLabels[type] || type;
    }
    
    highlightItem(index) {
        // Remove previous highlight
        const items = this.dropdown.querySelectorAll('li[role="option"]');
        items.forEach((item, i) => {
            item.classList.toggle('highlighted', i === index);
            item.setAttribute('aria-selected', i === index ? 'true' : 'false');
        });
        
        this.selectedIndex = index;
        
        // Update ARIA
        if (index >= 0 && items[index]) {
            this.input.setAttribute('aria-activedescendant', items[index].id);
        } else {
            this.input.removeAttribute('aria-activedescendant');
        }
    }
    
    highlightNext() {
        const max = this.suggestions.length - 1;
        const next = this.selectedIndex < max ? this.selectedIndex + 1 : 0;
        this.highlightItem(next);
    }
    
    highlightPrev() {
        const max = this.suggestions.length - 1;
        const prev = this.selectedIndex > 0 ? this.selectedIndex - 1 : max;
        this.highlightItem(prev);
    }
    
    selectItem(index) {
        const suggestion = this.suggestions[index];
        if (!suggestion) return;
        
        this.input.value = suggestion.short_name;
        this.selectedLocation = {
            lat: suggestion.lat,
            lng: suggestion.lng,
            name: suggestion.short_name,
            displayName: suggestion.display_name
        };
        
        this.close();
        
        // Callback
        if (this.options.onSelect) {
            this.options.onSelect(suggestion);
        }
        
        // Save to recent searches
        RecentSearches.add({
            text: suggestion.short_name,
            displayName: suggestion.display_name,
            lat: suggestion.lat,
            lng: suggestion.lng
        });
        
        // Announce selection
        announce(`Valt: ${suggestion.short_name}`);
    }
    
    open() {
        this.dropdown.classList.add('visible');
        this.input.setAttribute('aria-expanded', 'true');
    }
    
    close() {
        this.dropdown.classList.remove('visible');
        this.input.setAttribute('aria-expanded', 'false');
        this.input.removeAttribute('aria-activedescendant');
        this.selectedIndex = -1;
    }
    
    isOpen() {
        return this.dropdown.classList.contains('visible');
    }
    
    setLoading(loading) {
        this.container.classList.toggle('loading', loading);
    }
    
    announceResults(count) {
        if (count === 0) {
            announce('Inga resultat hittades');
        } else if (count === 1) {
            announce('1 förslag hittades');
        } else {
            announce(`${count} förslag hittades`);
        }
    }
    
    getSelectedLocation() {
        return this.selectedLocation;
    }
    
    clear() {
        this.input.value = '';
        this.selectedLocation = null;
        this.suggestions = [];
        this.close();
    }
}

// ============================================================================
// RECENT SEARCHES MODULE
// ============================================================================

const RecentSearches = {
    KEY: 'trafikapi_recent_searches',
    MAX_ITEMS: 5,
    
    get() {
        try {
            return JSON.parse(localStorage.getItem(this.KEY)) || [];
        } catch {
            return [];
        }
    },
    
    add(item) {
        const searches = this.get();
        // Remove duplicate
        const filtered = searches.filter(s => 
            s.text !== item.text || s.lat !== item.lat
        );
        // Add to front
        filtered.unshift(item);
        // Limit size
        const limited = filtered.slice(0, this.MAX_ITEMS);
        localStorage.setItem(this.KEY, JSON.stringify(limited));
        this.render();
    },
    
    clear() {
        localStorage.removeItem(this.KEY);
        this.render();
    },
    
    render() {
        const container = document.getElementById('recent-searches');
        const list = document.getElementById('recent-list');
        const searches = this.get();
        
        if (searches.length === 0) {
            container.style.display = 'none';
            return;
        }
        
        container.style.display = 'block';
        list.innerHTML = '';
        
        searches.forEach(search => {
            const li = document.createElement('li');
            li.textContent = search.text;
            li.title = search.displayName;
            li.addEventListener('click', () => {
                // Fill the focused input or origin
                const activeInput = document.activeElement;
                const targetInput = (activeInput && (activeInput.id === 'origin' || activeInput.id === 'destination'))
                    ? activeInput
                    : document.getElementById('origin');
                
                targetInput.value = search.text;
                targetInput.focus();
            });
            list.appendChild(li);
        });
    }
};

// ============================================================================
// ACCESSIBILITY HELPERS
// ============================================================================

function announce(message) {
    const announcer = document.getElementById('sr-announcements');
    if (announcer) {
        announcer.textContent = message;
        // Clear after a moment to allow re-announcement of same message
        setTimeout(() => { announcer.textContent = ''; }, 1000);
    }
}

// ============================================================================
// MAP INITIALIZATION
// ============================================================================

// Initialize the Leaflet map
const map = L.map('map').setView([59.33, 18.07], 7); // Default to Sweden

// Add OpenStreetMap tiles
L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
    maxZoom: 19,
    attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
}).addTo(map);

// Store map layers for easy clearing
let routeLayer = null;
let markersLayer = L.layerGroup().addTo(map);
let originMarker = null;
let destinationMarker = null;

// Event type icons and colors
const eventStyles = {
    accident: { color: '#c62828', icon: '🚨' },
    roadwork: { color: '#f57c00', icon: '🚧' },
    obstruction: { color: '#7b1fa2', icon: '⚠️' },
    weather: { color: '#0288d1', icon: '🌧️' },
    road_condition: { color: '#00796b', icon: '🛣️' },
    traffic_message: { color: '#1976d2', icon: 'ℹ️' },
    other: { color: '#757575', icon: '📍' }
};

// Create a custom marker icon
function createEventIcon(eventType) {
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
        popupAnchor: [0, -15]
    });
}

// Format distance
function formatDistance(meters) {
    if (meters >= 1000) {
        return (meters / 1000).toFixed(1) + ' km';
    }
    return Math.round(meters) + ' m';
}

// Format duration
function formatDuration(seconds) {
    const hours = Math.floor(seconds / 3600);
    const minutes = Math.round((seconds % 3600) / 60);
    
    if (hours > 0) {
        return `${hours}h ${minutes}m`;
    }
    return `${minutes} min`;
}

// Show error message
function showError(message) {
    const errorEl = document.getElementById('error-message');
    errorEl.textContent = message;
    errorEl.style.display = 'block';
    
    const warningEl = document.getElementById('warning-message');
    warningEl.style.display = 'none';
}

// Show warning message
function showWarning(message) {
    const warningEl = document.getElementById('warning-message');
    warningEl.textContent = message;
    warningEl.style.display = 'block';
}

// Hide messages
function hideMessages() {
    document.getElementById('error-message').style.display = 'none';
    document.getElementById('warning-message').style.display = 'none';
}

// Clear map layers
function clearMap() {
    if (routeLayer) {
        map.removeLayer(routeLayer);
        routeLayer = null;
    }
    markersLayer.clearLayers();
    if (originMarker) {
        map.removeLayer(originMarker);
        originMarker = null;
    }
    if (destinationMarker) {
        map.removeLayer(destinationMarker);
        destinationMarker = null;
    }
}

// Display route on map
function displayRoute(routeData) {
    // Clear previous route
    clearMap();
    
    // Extract coordinates for polyline
    const coordinates = routeData.route.coordinates.map(c => [c.lat, c.lng]);
    
    // Draw route polyline
    routeLayer = L.polyline(coordinates, {
        color: '#1e88e5',
        weight: 5,
        opacity: 0.8
    }).addTo(map);
    
    // Add origin marker
    originMarker = L.marker([routeData.origin.lat, routeData.origin.lng], {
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
            iconAnchor: [10, 10]
        })
    }).addTo(map);
    
    if (routeData.origin_name) {
        originMarker.bindPopup(`<strong>Start:</strong><br>${routeData.origin_name}`);
    }
    
    // Add destination marker
    destinationMarker = L.marker([routeData.destination.lat, routeData.destination.lng], {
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
            iconAnchor: [10, 10]
        })
    }).addTo(map);
    
    if (routeData.destination_name) {
        destinationMarker.bindPopup(`<strong>Destination:</strong><br>${routeData.destination_name}`);
    }
    
    // Fit map to route bounds
    const bounds = routeLayer.getBounds();
    map.fitBounds(bounds, { padding: [50, 50] });
    
    // Update route info
    document.getElementById('route-distance').textContent = formatDistance(routeData.route.distance_m);
    document.getElementById('route-duration').textContent = formatDuration(routeData.route.duration_s);
    document.getElementById('event-count').textContent = routeData.event_count;
    document.getElementById('route-info').style.display = 'block';
}

// Display events on map and in list
function displayEvents(events) {
    const eventsList = document.getElementById('events-list');
    eventsList.innerHTML = '';
    
    if (!events || events.length === 0) {
        eventsList.innerHTML = '<li class="no-events">No traffic events on this route</li>';
        return;
    }
    
    // Store markers by event ID for click handling
    const markers = {};
    
    events.forEach((event, index) => {
        // Add marker to map
        const marker = L.marker([event.location.lat, event.location.lng], {
            icon: createEventIcon(event.event_type)
        }).addTo(markersLayer);
        
        // Create popup content
        const popupContent = `
            <div class="popup-title">${event.title}</div>
            <div class="popup-type">${event.event_type.replace('_', ' ')}</div>
            ${event.description ? `<div class="popup-description">${event.description}</div>` : ''}
            ${event.location_text ? `<div class="popup-location">${event.location_text}</div>` : ''}
        `;
        marker.bindPopup(popupContent, { maxWidth: 300 });
        
        markers[event.id] = marker;
        
        // Add to list
        const li = document.createElement('li');
        li.className = 'event-item';
        li.dataset.type = event.event_type;
        li.dataset.eventId = event.id;
        
        const style = eventStyles[event.event_type] || eventStyles.other;
        
        li.innerHTML = `
            <div class="event-title">
                <span>${style.icon}</span>
                <span>${event.title}</span>
                <span class="event-type-badge">${event.event_type.replace('_', ' ')}</span>
            </div>
            ${event.description ? `<div class="event-description">${truncateText(event.description, 100)}</div>` : ''}
            ${event.road_number ? `<div class="event-location">Road ${event.road_number}</div>` : ''}
        `;
        
        // Click handler to zoom to marker
        li.addEventListener('click', () => {
            const m = markers[event.id];
            if (m) {
                map.setView(m.getLatLng(), 13);
                m.openPopup();
            }
        });
        
        eventsList.appendChild(li);
    });
}

// Truncate text helper
function truncateText(text, maxLength) {
    if (text.length <= maxLength) return text;
    return text.substring(0, maxLength) + '...';
}

// Set loading state
function setLoading(loading) {
    const btn = document.getElementById('search-btn');
    const btnText = btn.querySelector('.btn-text');
    const btnLoading = btn.querySelector('.btn-loading');
    
    btn.disabled = loading;
    btnText.style.display = loading ? 'none' : 'inline';
    btnLoading.style.display = loading ? 'inline' : 'none';
}

// Fetch route from API
async function fetchRoute(origin, destination) {
    setLoading(true);
    hideMessages();
    
    try {
        const response = await fetch('/api/route', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({ origin, destination })
        });
        
        const data = await response.json();
        
        if (!response.ok) {
            throw new Error(data.detail || 'Failed to calculate route');
        }
        
        // Display route
        displayRoute(data);
        
        // Display events
        displayEvents(data.events);
        
        // Check if there's a warning about API key
        if (data.event_count === 0) {
            // Check if API key is configured
            const healthResponse = await fetch('/api/health');
            const healthData = await healthResponse.json();
            
            if (!healthData.trafikverket_key_configured) {
                showWarning('⚠️ Ingen Trafikverket API-nyckel konfigurerad. Trafikhändelser visas inte. Ange TRAFIKVERKET_API_KEY i din .env-fil.');
            }
        }
        
    } catch (error) {
        console.error('Error fetching route:', error);
        showError(error.message);
    } finally {
        setLoading(false);
    }
}

// Form submit handler
document.getElementById('route-form').addEventListener('submit', async (e) => {
    e.preventDefault();
    
    const origin = document.getElementById('origin').value.trim();
    const destination = document.getElementById('destination').value.trim();
    
    if (!origin || !destination) {
        showError('Ange både start och destination');
        return;
    }
    
    await fetchRoute(origin, destination);
});

// Initialize with some default focus
document.getElementById('origin').focus();

// ============================================================================
// AUTOCOMPLETE INITIALIZATION
// ============================================================================

// Initialize autocomplete for both inputs
const originAutocomplete = new Autocomplete(document.getElementById('origin'), {
    onSelect: (suggestion) => {
        // Optionally move focus to destination
        setTimeout(() => {
            const destInput = document.getElementById('destination');
            if (!destInput.value) {
                destInput.focus();
            }
        }, 100);
    }
});

const destinationAutocomplete = new Autocomplete(document.getElementById('destination'), {
    onSelect: (suggestion) => {
        // Optionally trigger search if both fields are filled
        const originInput = document.getElementById('origin');
        if (originInput.value && suggestion) {
            // Give a brief moment before potentially searching
            setTimeout(() => {
                document.getElementById('search-btn').focus();
            }, 100);
        }
    }
});

// Swap locations button
document.getElementById('swap-locations').addEventListener('click', () => {
    const originInput = document.getElementById('origin');
    const destInput = document.getElementById('destination');
    
    // Swap values
    const tempValue = originInput.value;
    originInput.value = destInput.value;
    destInput.value = tempValue;
    
    // Swap selected locations
    const tempLocation = originAutocomplete.selectedLocation;
    originAutocomplete.selectedLocation = destinationAutocomplete.selectedLocation;
    destinationAutocomplete.selectedLocation = tempLocation;
    
    // Announce the swap
    announce('Start och destination har bytts');
    
    // Visual feedback
    const btn = document.getElementById('swap-locations');
    btn.style.transform = 'scale(1.1) rotate(180deg)';
    setTimeout(() => {
        btn.style.transform = '';
    }, 300);
});

// Initialize recent searches
RecentSearches.render();

// Clear recent searches button
document.getElementById('clear-recent').addEventListener('click', () => {
    RecentSearches.clear();
    announce('Sökhistorik rensad');
});

// Check API health on load
(async () => {
    try {
        const response = await fetch('/api/health');
        const data = await response.json();
        
        if (!data.trafikverket_key_configured) {
            showWarning('⚠️ Trafikverket API-nyckel är inte konfigurerad. Ange TRAFIKVERKET_API_KEY i din .env-fil för att se trafikhändelser.');
        }
    } catch (error) {
        console.warn('Could not check API health:', error);
    }
})();
