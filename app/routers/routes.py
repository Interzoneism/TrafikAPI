"""API routes for route and traffic information."""

import logging
from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.responses import JSONResponse
from typing import Optional
from pydantic import BaseModel
from slowapi import Limiter
from slowapi.util import get_remote_address

from ..config import get_settings
from ..models.route import (
    RouteRequest, 
    RouteResponse, 
    RouteGeometry,
    Coordinate,
    LocationInput,
)
from ..models.traffic import TrafficEvent
from ..services.geocoding import GeocodingService, GeocodingError
from ..services.routing import RoutingService, RoutingError
from ..services.trafikverket import TrafikverketService, TrafikverketError
from ..services.cache import cache

logger = logging.getLogger(__name__)

# Rate limiter instance
limiter = Limiter(key_func=get_remote_address)

router = APIRouter(prefix="/api", tags=["routes"])


class AutocompleteSuggestion(BaseModel):
    """A single autocomplete suggestion."""
    place_id: str
    display_name: str
    short_name: str
    place_type: str
    lat: float
    lng: float
    icon: str


class AutocompleteResponse(BaseModel):
    """Response from autocomplete endpoint."""
    suggestions: list[AutocompleteSuggestion]
    query: str


@router.get("/autocomplete", response_model=AutocompleteResponse)
@limiter.limit("30/minute")
async def autocomplete_places(
    request: Request,
    q: str = Query(..., min_length=2, max_length=200, description="Search query"),
    limit: int = Query(6, ge=1, le=10, description="Maximum number of suggestions"),
    focus_lat: Optional[float] = Query(None, ge=-90, le=90, description="Latitude to bias results"),
    focus_lng: Optional[float] = Query(None, ge=-180, le=180, description="Longitude to bias results"),
):
    """
    Get autocomplete suggestions for Swedish places and addresses.
    
    This endpoint is optimized for fast autocomplete with:
    - Swedish language results
    - Structured address parsing
    - Location-based biasing
    - Caching for common queries
    
    Example: /api/autocomplete?q=stockholm
    """
    geocoding = GeocodingService()
    
    try:
        results = await geocoding.autocomplete(
            query=q,
            limit=limit,
            focus_lat=focus_lat,
            focus_lng=focus_lng,
        )
        
        suggestions = [
            AutocompleteSuggestion(
                place_id=r.place_id,
                display_name=r.display_name,
                short_name=r.short_name,
                place_type=r.place_type,
                lat=r.lat,
                lng=r.lng,
                icon=r.icon,
            )
            for r in results
        ]
        
        return AutocompleteResponse(
            suggestions=suggestions,
            query=q,
        )
        
    except Exception as e:
        logger.error(f"Autocomplete error for '{q}': {e}")
        # Return empty results instead of error for better UX
        return AutocompleteResponse(suggestions=[], query=q)


async def resolve_location(location: LocationInput) -> tuple[Coordinate, Optional[str]]:
    """
    Resolve a location input to coordinates.
    
    Returns:
        Tuple of (Coordinate, display_name or None)
    """
    if location.coordinate:
        return location.coordinate, None
    
    if location.text:
        geocoding = GeocodingService()
        try:
            return await geocoding.geocode(location.text)
        except GeocodingError as e:
            raise HTTPException(status_code=400, detail=str(e))
    
    raise HTTPException(status_code=400, detail="No location provided")


@router.post("/route", response_model=RouteResponse)
@limiter.limit("10/minute")
async def calculate_route(request: Request, route_request: RouteRequest):
    """
    Calculate a driving route and return traffic events along it.
    
    This endpoint:
    1. Geocodes text locations to coordinates (if needed)
    2. Calculates a driving route using OSRM
    3. Queries Trafikverket for traffic events in the route corridor
    4. Filters events to only those near the route
    
    Returns route geometry and relevant traffic events.
    """
    settings = get_settings()
    
    # Resolve origin and destination
    try:
        origin_coord, origin_name = await resolve_location(route_request.origin)
        dest_coord, dest_name = await resolve_location(route_request.destination)
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Location resolution error: {e}")
        raise HTTPException(status_code=400, detail=f"Failed to resolve locations: {e}")
    
    # Calculate route
    routing = RoutingService()
    try:
        route = await routing.get_route(origin_coord, dest_coord)
    except RoutingError as e:
        logger.error(f"Routing error: {e}")
        raise HTTPException(status_code=502, detail=f"Routing failed: {e}")
    
    # Determine corridor buffer
    buffer_km = route_request.corridor_buffer_km or settings.corridor_buffer_km
    
    # Get expanded bbox for traffic query
    expanded_bbox = route.bbox.expand(buffer_km)
    
    # Query Trafikverket for events
    trafikverket = TrafikverketService()
    try:
        traffic_response = await trafikverket.get_traffic_events(expanded_bbox)
    except TrafikverketError as e:
        logger.error(f"Trafikverket error: {e}")
        # Don't fail the request, just return empty events with error message
        traffic_response = None
    
    # Filter events to route corridor
    filtered_events = []
    api_warning = None
    
    if traffic_response:
        if traffic_response.api_error:
            api_warning = traffic_response.api_error
            logger.warning(f"Trafikverket API warning: {api_warning}")
        
        if traffic_response.events:
            filtered_events = trafikverket.filter_events_by_corridor(
                traffic_response.events,
                route.coordinates,
                buffer_km,
            )
    
    # Build response
    response = RouteResponse(
        origin=origin_coord,
        origin_name=origin_name,
        destination=dest_coord,
        destination_name=dest_name,
        route=route,
        events=filtered_events,
        event_count=len(filtered_events),
        corridor_buffer_km=buffer_km,
    )
    
    return response


@router.get("/route")
@limiter.limit("10/minute")
async def calculate_route_get(
    request: Request,
    origin: str = Query(..., description="Origin place name or address"),
    destination: str = Query(..., description="Destination place name or address"),
    buffer_km: Optional[float] = Query(
        None, 
        ge=0.1, 
        le=50,
        description="Corridor buffer in km"
    ),
):
    """
    Calculate a driving route (GET version for simple testing).
    
    Example: /api/route?origin=Stockholm&destination=Uppsala
    """
    route_req = RouteRequest(
        origin=origin,
        destination=destination,
        corridor_buffer_km=buffer_km,
    )
    return await calculate_route(request, route_req)


@router.get("/health")
@limiter.limit("60/minute")
async def health_check(request: Request):
    """Health check endpoint."""
    settings = get_settings()
    return {
        "status": "healthy",
        "trafikverket_key_configured": bool(settings.trafikverket_api_key),
        "cache_stats": cache.get_stats(),
    }


@router.post("/cache/clear")
async def clear_cache():
    """Clear all cached data."""
    cache.clear()
    return {"status": "cache cleared"}
