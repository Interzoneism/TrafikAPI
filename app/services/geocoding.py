"""Geocoding service using Nominatim (OpenStreetMap) optimized for Sweden."""

import logging
from typing import Optional
from dataclasses import dataclass

import httpx

from ..config import get_settings
from ..models.route import Coordinate
from .cache import cache
from .http_client import get_http_client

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
        
        # Use Photon API for autocomplete - it handles partial matching well
        # Photon is specifically designed for autocomplete use cases
        photon_url = "https://photon.komoot.io/api"
        
        params = {
            "q": query,
            "limit": min(limit * 2, 20),  # Get more results to filter
            "lang": "en",  # Photon doesn't support Swedish, use English
        }
        
        # Add location bias if provided (Photon uses lat/lon params)
        if focus_lat is not None and focus_lng is not None:
            params["lat"] = focus_lat
            params["lon"] = focus_lng
        
        headers = {
            "User-Agent": self.user_agent,
        }
        
        try:
            client = await get_http_client()
            response = await client.get(
                photon_url,
                params=params,
                headers=headers,
            )
            response.raise_for_status()
            data = response.json()
            results = data.get("features", [])
                
        except httpx.TimeoutException:
            logger.warning(f"Autocomplete timeout for query: {query}")
            return []
        except Exception as e:
            logger.warning(f"Autocomplete error: {e}")
            return []
        
        # Transform Photon results
        suggestions = []
        query_lower = query.lower()
        
        for r in results:
            props = r.get("properties", {})
            geometry = r.get("geometry", {})
            coords = geometry.get("coordinates", [0, 0])
            
            # Filter to Sweden only
            if props.get("countrycode", "").upper() != "SE":
                continue
            
            # Build short name and display name from Photon properties
            short_name, display_name = self._format_photon_result(props)
            place_type = props.get("osm_value", props.get("type", "place"))
            class_name = props.get("osm_key", "")
            
            # Calculate relevance score based on how well it matches the query
            relevance = 0.0
            short_lower = short_name.lower()
            
            # Exact match gets highest score
            if short_lower == query_lower:
                relevance = 10.0
            # Starts with query gets high score
            elif short_lower.startswith(query_lower):
                relevance = 8.0
            # Contains query gets medium score
            elif query_lower in short_lower:
                relevance = 5.0
            # Check display name too
            elif query_lower in display_name.lower():
                relevance = 3.0
            else:
                relevance = 1.0
            
            suggestion = AutocompleteResult(
                place_id=f"{props.get('osm_type', 'N')}{props.get('osm_id', '')}",
                display_name=display_name,
                short_name=short_name,
                place_type=place_type,
                lat=float(coords[1]),  # Photon uses [lon, lat]
                lng=float(coords[0]),
                importance=relevance,
                icon=get_place_icon(place_type, class_name),
            )
            suggestions.append(suggestion)
        
        # Sort by relevance (most relevant first)
        suggestions.sort(key=lambda x: x.importance, reverse=True)
        
        # Limit to requested number after sorting
        suggestions = suggestions[:limit]
        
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
    
    def _format_photon_result(self, props: dict) -> tuple[str, str]:
        """
        Format a Photon result into Swedish-friendly display names.
        
        Args:
            props: Photon properties dictionary
            
        Returns:
            Tuple of (short_name, full_display_name)
        """
        parts = []
        
        # Primary name
        name = props.get("name", "")
        if name:
            parts.append(name)
        
        # Street address
        street = props.get("street", "")
        housenumber = props.get("housenumber", "")
        if street:
            if housenumber:
                street = f"{street} {housenumber}"
            if street not in parts:
                parts.append(street)
        
        # City/locality
        city = (
            props.get("city") or 
            props.get("town") or 
            props.get("village") or 
            props.get("locality") or
            props.get("district")
        )
        if city and city not in parts:
            parts.append(city)
        
        # County
        county = props.get("county", "")
        
        # Create short name (max 3 parts)
        short_name = ", ".join(parts[:3]) if parts else name or "Unknown"
        
        # Create full display name
        display_parts = parts.copy()
        if county and county not in display_parts:
            display_parts.append(county)
        
        display_name = ", ".join(display_parts) if display_parts else short_name
        
        return short_name, display_name
    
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
            client = await get_http_client()
            response = await client.get(
                f"{self.base_url}/search",
                params=params,
                headers=headers,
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
            client = await get_http_client()
            response = await client.get(
                f"{self.base_url}/reverse",
                params=params,
                headers=headers,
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
