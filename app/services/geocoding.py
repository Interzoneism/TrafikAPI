"""Geocoding service using Nominatim (OpenStreetMap) optimized for Sweden."""

import logging
from typing import Optional
from dataclasses import dataclass

import httpx

from ..config import get_settings
from ..models.route import Coordinate
from .cache import cache

logger = logging.getLogger(__name__)


@dataclass
class AutocompleteResult:
    """A single autocomplete suggestion."""
    place_id: str
    display_name: str
    short_name: str
    place_type: str
    lat: float
    lng: float
    importance: float
    icon: str  # Emoji icon based on type


class GeocodingError(Exception):
    """Error during geocoding operation."""
    pass


# Swedish place type mappings for better UX
PLACE_TYPE_ICONS = {
    "city": "🏙️",
    "town": "🏘️",
    "village": "🏘️",
    "hamlet": "🏠",
    "suburb": "🏘️",
    "neighbourhood": "🏘️",
    "municipality": "🏛️",
    "county": "🗺️",
    "state": "🗺️",
    "country": "🌍",
    "railway": "🚂",
    "station": "🚉",
    "bus_stop": "🚌",
    "aerodrome": "✈️",
    "airport": "✈️",
    "hospital": "🏥",
    "school": "🏫",
    "university": "🎓",
    "restaurant": "🍽️",
    "cafe": "☕",
    "hotel": "🏨",
    "shop": "🛒",
    "supermarket": "🛒",
    "park": "🌳",
    "sports": "⚽",
    "stadium": "🏟️",
    "museum": "🏛️",
    "theatre": "🎭",
    "cinema": "🎬",
    "church": "⛪",
    "parking": "🅿️",
    "fuel": "⛽",
    "road": "🛣️",
    "street": "🛣️",
    "house": "🏠",
    "building": "🏢",
    "office": "🏢",
    "industrial": "🏭",
    "residential": "🏠",
    "commercial": "🏪",
}


def get_place_icon(place_type: str, class_name: str = "") -> str:
    """Get an appropriate icon for a place type."""
    # Check direct match
    if place_type in PLACE_TYPE_ICONS:
        return PLACE_TYPE_ICONS[place_type]
    # Check class name
    if class_name in PLACE_TYPE_ICONS:
        return PLACE_TYPE_ICONS[class_name]
    # Check partial matches
    for key, icon in PLACE_TYPE_ICONS.items():
        if key in place_type.lower() or key in class_name.lower():
            return icon
    return "📍"  # Default location pin


def format_swedish_address(result: dict) -> tuple[str, str]:
    """
    Format a Nominatim result into Swedish-friendly display names.
    
    Returns:
        Tuple of (short_name, full_display_name)
    """
    address = result.get("address", {})
    display_name = result.get("display_name", "")
    
    # Build short name from structured address
    parts = []
    
    # Primary name
    name = result.get("name") or result.get("namedetails", {}).get("name")
    if name:
        parts.append(name)
    
    # Street address
    if address.get("road"):
        road = address["road"]
        if address.get("house_number"):
            road = f"{road} {address['house_number']}"
        if not name or name != road:
            parts.append(road)
    
    # City/town
    city = (
        address.get("city") or 
        address.get("town") or 
        address.get("village") or 
        address.get("municipality") or
        address.get("suburb")
    )
    if city and city not in parts:
        parts.append(city)
    
    # Create short name
    short_name = ", ".join(parts[:3]) if parts else display_name.split(",")[0]
    
    # Clean up full display name (remove ", Sweden" if present)
    if display_name.endswith(", Sverige"):
        display_name = display_name[:-9]
    elif display_name.endswith(", Sweden"):
        display_name = display_name[:-8]
    
    return short_name, display_name


class GeocodingService:
    """Geocoding service using Nominatim optimized for Sweden."""
    
    def __init__(self):
        settings = get_settings()
        self.base_url = settings.nominatim_api_url
        self.user_agent = settings.nominatim_user_agent
        self.cache_ttl = settings.cache_geocode_ttl
    
    async def autocomplete(
        self, 
        query: str, 
        limit: int = 6,
        focus_lat: Optional[float] = None,
        focus_lng: Optional[float] = None,
    ) -> list[AutocompleteResult]:
        """
        Get autocomplete suggestions for a search query.
        
        Optimized for Swedish addresses with:
        - Swedish language results
        - Structured address parsing
        - Relevance-based sorting
        - POI and address support
        
        Args:
            query: Search query (partial address, place name, etc.)
            limit: Maximum number of results
            focus_lat: Optional latitude to bias results towards
            focus_lng: Optional longitude to bias results towards
            
        Returns:
            List of AutocompleteResult
        """
        if not query or len(query) < 2:
            return []
        
        # Check cache
        cache_key = {
            "query": query.lower(), 
            "limit": limit,
            "focus": f"{focus_lat},{focus_lng}" if focus_lat else None
        }
        cached = cache.get("autocomplete", cache_key)
        if cached:
            return [AutocompleteResult(**r) for r in cached]
        
        # Build Nominatim request - optimized for autocomplete
        params = {
            "q": query,
            "format": "json",
            "limit": limit,
            "countrycodes": "se",  # Sweden only
            "addressdetails": 1,   # Get structured address
            "namedetails": 1,      # Get name variants
            "accept-language": "sv,en",  # Swedish first, English fallback
            "dedupe": 1,           # Remove duplicates
        }
        
        # Add location bias if provided
        if focus_lat is not None and focus_lng is not None:
            # Nominatim viewbox for biasing (not strictly limiting)
            # Create a ~100km viewbox around the focus point
            delta = 1.0  # Roughly 100km
            params["viewbox"] = f"{focus_lng-delta},{focus_lat+delta},{focus_lng+delta},{focus_lat-delta}"
            params["bounded"] = 0  # Don't strictly limit, just bias
        
        headers = {
            "User-Agent": self.user_agent,
        }
        
        try:
            async with httpx.AsyncClient() as client:
                response = await client.get(
                    f"{self.base_url}/search",
                    params=params,
                    headers=headers,
                    timeout=5.0,  # Shorter timeout for autocomplete
                )
                response.raise_for_status()
                results = response.json()
                
        except httpx.TimeoutException:
            logger.warning(f"Autocomplete timeout for query: {query}")
            return []
        except Exception as e:
            logger.warning(f"Autocomplete error: {e}")
            return []
        
        # Transform results
        suggestions = []
        for r in results:
            short_name, display_name = format_swedish_address(r)
            place_type = r.get("type", "place")
            class_name = r.get("class", "")
            
            suggestion = AutocompleteResult(
                place_id=str(r.get("place_id", "")),
                display_name=display_name,
                short_name=short_name,
                place_type=place_type,
                lat=float(r["lat"]),
                lng=float(r["lon"]),
                importance=float(r.get("importance", 0)),
                icon=get_place_icon(place_type, class_name),
            )
            suggestions.append(suggestion)
        
        # Sort by importance (most important first)
        suggestions.sort(key=lambda x: x.importance, reverse=True)
        
        # Cache results (shorter TTL for autocomplete - 5 minutes)
        cache.set(
            "autocomplete",
            cache_key,
            [
                {
                    "place_id": s.place_id,
                    "display_name": s.display_name,
                    "short_name": s.short_name,
                    "place_type": s.place_type,
                    "lat": s.lat,
                    "lng": s.lng,
                    "importance": s.importance,
                    "icon": s.icon,
                }
                for s in suggestions
            ],
            300,  # 5 minute cache for autocomplete
        )
        
        logger.debug(f"Autocomplete '{query}': {len(suggestions)} results")
        return suggestions
    
    async def geocode(self, query: str, country: str = "Sweden") -> tuple[Coordinate, str]:
        """
        Geocode an address/place name to coordinates.
        
        Args:
            query: Place name or address to geocode
            country: Country bias for search
            
        Returns:
            Tuple of (Coordinate, display_name)
            
        Raises:
            GeocodingError: If geocoding fails
        """
        # Check cache first
        cache_key = {"query": query.lower(), "country": country}
        cached = cache.get("geocode", cache_key)
        if cached:
            return Coordinate(**cached["coord"]), cached["name"]
        
        # Build request
        params = {
            "q": query,
            "format": "json",
            "limit": 1,
            "countrycodes": "se" if country.lower() == "sweden" else "",
        }
        
        headers = {
            "User-Agent": self.user_agent,
        }
        
        try:
            async with httpx.AsyncClient() as client:
                response = await client.get(
                    f"{self.base_url}/search",
                    params=params,
                    headers=headers,
                    timeout=10.0,
                )
                response.raise_for_status()
                results = response.json()
                
        except httpx.TimeoutException:
            logger.error(f"Geocoding timeout for query: {query}")
            raise GeocodingError(f"Geocoding service timed out for '{query}'")
        except httpx.HTTPStatusError as e:
            logger.error(f"Geocoding HTTP error: {e.response.status_code}")
            raise GeocodingError(f"Geocoding service error: {e.response.status_code}")
        except Exception as e:
            logger.error(f"Geocoding error: {e}")
            raise GeocodingError(f"Geocoding failed: {str(e)}")
        
        if not results:
            raise GeocodingError(f"No results found for '{query}'")
        
        result = results[0]
        coord = Coordinate(
            lat=float(result["lat"]),
            lng=float(result["lon"]),
        )
        display_name = result.get("display_name", query)
        
        # Cache the result
        cache.set(
            "geocode", 
            cache_key, 
            {"coord": coord.model_dump(), "name": display_name},
            self.cache_ttl
        )
        
        logger.info(f"Geocoded '{query}' to {coord.lat}, {coord.lng}")
        return coord, display_name
    
    async def reverse_geocode(self, coord: Coordinate) -> Optional[str]:
        """
        Reverse geocode coordinates to a place name.
        
        Args:
            coord: Coordinates to reverse geocode
            
        Returns:
            Display name or None if not found
        """
        cache_key = {"lat": coord.lat, "lng": coord.lng}
        cached = cache.get("reverse_geocode", cache_key)
        if cached:
            return cached
        
        params = {
            "lat": coord.lat,
            "lon": coord.lng,
            "format": "json",
        }
        
        headers = {
            "User-Agent": self.user_agent,
        }
        
        try:
            async with httpx.AsyncClient() as client:
                response = await client.get(
                    f"{self.base_url}/reverse",
                    params=params,
                    headers=headers,
                    timeout=10.0,
                )
                response.raise_for_status()
                result = response.json()
                
        except Exception as e:
            logger.warning(f"Reverse geocoding failed: {e}")
            return None
        
        display_name = result.get("display_name")
        if display_name:
            cache.set("reverse_geocode", cache_key, display_name, self.cache_ttl)
        
        return display_name
