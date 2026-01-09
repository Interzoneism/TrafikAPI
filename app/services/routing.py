"""Routing service using OSRM."""

import logging
from typing import Optional

import httpx

from ..config import get_settings
from ..models.route import Coordinate, RouteGeometry, BoundingBox
from .cache import cache

logger = logging.getLogger(__name__)


class RoutingError(Exception):
    """Error during routing operation."""
    pass


class RoutingService:
    """Routing service using OSRM."""
    
    def __init__(self):
        settings = get_settings()
        self.base_url = settings.osrm_api_url
        self.cache_ttl = settings.cache_routing_ttl
    
    async def get_route(
        self, 
        origin: Coordinate, 
        destination: Coordinate,
        profile: str = "driving"
    ) -> RouteGeometry:
        """
        Calculate a route between two points.
        
        Args:
            origin: Starting point
            destination: Ending point
            profile: Routing profile (driving, cycling, walking)
            
        Returns:
            RouteGeometry with coordinates and metadata
            
        Raises:
            RoutingError: If routing fails
        """
        # Check cache first
        cache_key = {
            "origin": origin.model_dump(),
            "destination": destination.model_dump(),
            "profile": profile,
        }
        cached = cache.get("route", cache_key)
        if cached:
            return RouteGeometry(**cached)
        
        # OSRM expects lng,lat order
        coords = f"{origin.lng},{origin.lat};{destination.lng},{destination.lat}"
        url = f"{self.base_url}/route/v1/{profile}/{coords}"
        
        params = {
            "overview": "full",
            "geometries": "geojson",
            "steps": "false",
        }
        
        try:
            async with httpx.AsyncClient() as client:
                response = await client.get(
                    url,
                    params=params,
                    timeout=15.0,
                )
                response.raise_for_status()
                data = response.json()
                
        except httpx.TimeoutException:
            logger.error("Routing service timeout")
            raise RoutingError("Routing service timed out")
        except httpx.HTTPStatusError as e:
            logger.error(f"Routing HTTP error: {e.response.status_code}")
            raise RoutingError(f"Routing service error: {e.response.status_code}")
        except Exception as e:
            logger.error(f"Routing error: {e}")
            raise RoutingError(f"Routing failed: {str(e)}")
        
        if data.get("code") != "Ok":
            message = data.get("message", "Unknown routing error")
            raise RoutingError(f"Routing failed: {message}")
        
        routes = data.get("routes", [])
        if not routes:
            raise RoutingError("No route found between the specified points")
        
        route = routes[0]
        geometry = route.get("geometry", {})
        geojson_coords = geometry.get("coordinates", [])
        
        # Convert GeoJSON [lng, lat] to our Coordinate format [lat, lng]
        coordinates = [
            Coordinate(lat=coord[1], lng=coord[0])
            for coord in geojson_coords
        ]
        
        if not coordinates:
            raise RoutingError("Route has no coordinates")
        
        # Calculate bounding box
        lats = [c.lat for c in coordinates]
        lngs = [c.lng for c in coordinates]
        bbox = BoundingBox(
            min_lat=min(lats),
            max_lat=max(lats),
            min_lng=min(lngs),
            max_lng=max(lngs),
        )
        
        route_geometry = RouteGeometry(
            coordinates=coordinates,
            distance_m=route.get("distance", 0),
            duration_s=route.get("duration", 0),
            bbox=bbox,
        )
        
        # Cache the result
        cache.set("route", cache_key, route_geometry.model_dump(), self.cache_ttl)
        
        logger.info(
            f"Route calculated: {route_geometry.distance_m/1000:.1f}km, "
            f"{route_geometry.duration_s/60:.0f}min"
        )
        return route_geometry
    
    def is_point_near_route(
        self, 
        point: Coordinate, 
        route_coords: list[Coordinate],
        buffer_km: float
    ) -> bool:
        """
        Check if a point is within buffer distance of the route.
        Uses a simple segment-based approach.
        
        Args:
            point: Point to check
            route_coords: Route coordinates
            buffer_km: Buffer distance in km
            
        Returns:
            True if point is near the route
        """
        from math import radians, cos, sin, sqrt, atan2
        
        def haversine_distance(p1: Coordinate, p2: Coordinate) -> float:
            """Calculate distance between two points in km."""
            R = 6371  # Earth radius in km
            
            lat1, lon1 = radians(p1.lat), radians(p1.lng)
            lat2, lon2 = radians(p2.lat), radians(p2.lng)
            
            dlat = lat2 - lat1
            dlon = lon2 - lon1
            
            a = sin(dlat/2)**2 + cos(lat1) * cos(lat2) * sin(dlon/2)**2
            c = 2 * atan2(sqrt(a), sqrt(1-a))
            
            return R * c
        
        def point_to_segment_distance(p: Coordinate, a: Coordinate, b: Coordinate) -> float:
            """Calculate minimum distance from point p to line segment a-b in km."""
            # If segment is very short, just use distance to a
            seg_len = haversine_distance(a, b)
            if seg_len < 0.001:  # Less than 1 meter
                return haversine_distance(p, a)
            
            # Project point onto segment
            # Using simple linear interpolation approximation
            t = max(0, min(1, (
                ((p.lat - a.lat) * (b.lat - a.lat) + (p.lng - a.lng) * (b.lng - a.lng)) /
                ((b.lat - a.lat)**2 + (b.lng - a.lng)**2 + 1e-10)
            )))
            
            proj = Coordinate(
                lat=a.lat + t * (b.lat - a.lat),
                lng=a.lng + t * (b.lng - a.lng),
            )
            
            return haversine_distance(p, proj)
        
        # Check distance to each segment
        # For performance, sample every Nth point for long routes
        step = max(1, len(route_coords) // 200)
        sampled = route_coords[::step]
        
        for i in range(len(sampled) - 1):
            dist = point_to_segment_distance(point, sampled[i], sampled[i + 1])
            if dist <= buffer_km:
                return True
        
        return False
