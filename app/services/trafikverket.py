"""Trafikverket API service for traffic information."""

import logging
from datetime import datetime
from typing import Optional

import httpx

from ..config import get_settings
from ..models.route import Coordinate, BoundingBox
from ..models.traffic import (
    TrafficEvent, 
    TrafficEventType, 
    TrafficEventSeverity,
    TrafikverketResponse,
)
from .cache import cache
from .http_client import get_http_client

logger = logging.getLogger(__name__)


class TrafikverketError(Exception):
    """Error during Trafikverket API operation."""
    pass


class TrafikverketService:
    """Service for querying Trafikverket traffic data API."""
    
    # Mapping from Trafikverket deviation types to our event types
    DEVIATION_TYPE_MAP = {
        "Accident": TrafficEventType.ACCIDENT,
        "Olycka": TrafficEventType.ACCIDENT,
        "RoadWork": TrafficEventType.ROADWORK,
        "Vägarbete": TrafficEventType.ROADWORK,
        "Obstacle": TrafficEventType.OBSTRUCTION,
        "Hinder": TrafficEventType.OBSTRUCTION,
        "TrafficMessage": TrafficEventType.TRAFFIC_MESSAGE,
        "Trafikmeddelande": TrafficEventType.TRAFFIC_MESSAGE,
        "Weather": TrafficEventType.WEATHER,
        "Väder": TrafficEventType.WEATHER,
    }
    
    # Mapping for severity
    SEVERITY_MAP = {
        "1": TrafficEventSeverity.LOW,
        "2": TrafficEventSeverity.MEDIUM,
        "3": TrafficEventSeverity.HIGH,
        "4": TrafficEventSeverity.CRITICAL,
        "5": TrafficEventSeverity.CRITICAL,
    }
    
    def __init__(self):
        settings = get_settings()
        self.api_url = settings.trafikverket_api_url
        self.api_key = settings.trafikverket_api_key
        self.cache_ttl = settings.cache_trafikverket_ttl
    
    def _build_situation_request(self, bbox: BoundingBox) -> str:
        """Build XML request for Situation (incidents/roadworks) data."""
        logger.debug(f"Building Situation request for bbox: {bbox}")
        return f"""
        <REQUEST>
            <LOGIN authenticationkey="{self.api_key}"/>
            <QUERY objecttype="Situation" schemaversion="1.5">
                <FILTER>
                    <WITHIN name="Deviation.Geometry.Point.WGS84" shape="box" 
                            value="{bbox.min_lng} {bbox.min_lat}, {bbox.max_lng} {bbox.max_lat}"/>
                </FILTER>
                <INCLUDE>Deviation.Id</INCLUDE>
                <INCLUDE>Deviation.Header</INCLUDE>
                <INCLUDE>Deviation.Message</INCLUDE>
                <INCLUDE>Deviation.IconId</INCLUDE>
                <INCLUDE>Deviation.LocationDescriptor</INCLUDE>
                <INCLUDE>Deviation.Geometry</INCLUDE>
                <INCLUDE>Deviation.RoadNumber</INCLUDE>
                <INCLUDE>Deviation.SeverityCode</INCLUDE>
                <INCLUDE>Deviation.StartTime</INCLUDE>
                <INCLUDE>Deviation.EndTime</INCLUDE>
                <INCLUDE>Deviation.MessageType</INCLUDE>
                <INCLUDE>Deviation.MessageCode</INCLUDE>
            </QUERY>
        </REQUEST>
        """
    
    def _build_road_condition_request(self, bbox: BoundingBox) -> str:
        """Build XML request for RoadCondition (weather/road surface) data."""
        # Convert WGS84 bbox to approximate SWEREF99TM coordinates
        # Using simplified conversion for Swedish coordinates
        sweref_bbox = self._wgs84_to_sweref99tm_bbox(bbox)
        logger.debug(f"Building RoadCondition request for SWEREF99TM bbox: {sweref_bbox}")
        return f"""
        <REQUEST>
            <LOGIN authenticationkey="{self.api_key}"/>
            <QUERY objecttype="RoadCondition" schemaversion="1.2">
                <FILTER>
                    <WITHIN name="Geometry.SWEREF99TM" shape="box" 
                            value="{sweref_bbox['min_x']} {sweref_bbox['min_y']}, {sweref_bbox['max_x']} {sweref_bbox['max_y']}"/>
                </FILTER>
                <INCLUDE>Id</INCLUDE>
                <INCLUDE>Cause</INCLUDE>
                <INCLUDE>ConditionCode</INCLUDE>
                <INCLUDE>ConditionInfo</INCLUDE>
                <INCLUDE>ConditionText</INCLUDE>
                <INCLUDE>CountyNo</INCLUDE>
                <INCLUDE>Geometry.WGS84</INCLUDE>
                <INCLUDE>RoadNumber</INCLUDE>
                <INCLUDE>RoadNumberNumeric</INCLUDE>
                <INCLUDE>StartTime</INCLUDE>
                <INCLUDE>EndTime</INCLUDE>
                <INCLUDE>ModifiedTime</INCLUDE>
            </QUERY>
        </REQUEST>
        """
    
    def _wgs84_to_sweref99tm_bbox(self, bbox: BoundingBox) -> dict:
        """
        Convert WGS84 bounding box to approximate SWEREF99TM coordinates.
        
        This is a simplified conversion that works reasonably well for Sweden.
        For production use, consider using pyproj for accurate conversion.
        
        SWEREF99TM uses meters with origin at equator (N) and central meridian 15°E.
        """
        import math
        
        def wgs84_to_sweref99tm(lat: float, lng: float) -> tuple[float, float]:
            """Simplified WGS84 to SWEREF99TM conversion for Sweden."""
            # Constants for SWEREF99TM
            a = 6378137.0  # Semi-major axis
            f = 1 / 298.257222101  # Flattening
            k0 = 0.9996  # Scale factor
            lng0 = 15.0  # Central meridian in degrees
            false_easting = 500000.0
            false_northing = 0.0
            
            # Convert to radians
            lat_rad = math.radians(lat)
            lng_rad = math.radians(lng)
            lng0_rad = math.radians(lng0)
            
            # Calculate eccentricity squared
            e2 = 2 * f - f * f
            e_prime2 = e2 / (1 - e2)
            
            # Calculate N (radius of curvature in prime vertical)
            N = a / math.sqrt(1 - e2 * math.sin(lat_rad) ** 2)
            
            # Calculate T, C, A, M
            T = math.tan(lat_rad) ** 2
            C = e_prime2 * math.cos(lat_rad) ** 2
            A = (lng_rad - lng0_rad) * math.cos(lat_rad)
            
            # Calculate M (arc length along central meridian)
            M = a * (
                (1 - e2/4 - 3*e2**2/64 - 5*e2**3/256) * lat_rad
                - (3*e2/8 + 3*e2**2/32 + 45*e2**3/1024) * math.sin(2*lat_rad)
                + (15*e2**2/256 + 45*e2**3/1024) * math.sin(4*lat_rad)
                - (35*e2**3/3072) * math.sin(6*lat_rad)
            )
            
            # Calculate easting and northing
            x = false_easting + k0 * N * (
                A + (1-T+C) * A**3/6 
                + (5-18*T+T**2+72*C-58*e_prime2) * A**5/120
            )
            y = false_northing + k0 * (
                M + N * math.tan(lat_rad) * (
                    A**2/2 + (5-T+9*C+4*C**2) * A**4/24
                    + (61-58*T+T**2+600*C-330*e_prime2) * A**6/720
                )
            )
            
            return x, y
        
        # Convert all four corners and find min/max
        min_x, min_y = wgs84_to_sweref99tm(bbox.min_lat, bbox.min_lng)
        max_x, max_y = wgs84_to_sweref99tm(bbox.max_lat, bbox.max_lng)
        
        # Ensure min/max are correct
        return {
            'min_x': int(min(min_x, max_x)),
            'min_y': int(min(min_y, max_y)),
            'max_x': int(max(min_x, max_x)),
            'max_y': int(max(min_y, max_y)),
        }
    
    def _map_condition_code_to_severity(self, code: int) -> TrafficEventSeverity:
        """Map RoadCondition ConditionCode to severity level."""
        # ConditionCode meanings from Trafikverket:
        # 1 = Normalt (Normal)
        # 2 = Besvärligt (Difficult)
        # 3 = Mycket besvärligt (Very difficult)
        if code <= 1:
            return TrafficEventSeverity.LOW
        elif code == 2:
            return TrafficEventSeverity.MEDIUM
        elif code >= 3:
            return TrafficEventSeverity.HIGH
        return TrafficEventSeverity.MEDIUM
    
    def _parse_coordinate_from_wgs84(self, wgs84: str) -> Optional[Coordinate]:
        """
        Parse WGS84 geometry string to coordinate.
        Expected format: POINT (lng lat) or first point of LINESTRING/POLYGON
        """
        if not wgs84:
            return None
        
        try:
            # Extract coordinates from various WKT formats
            wgs84 = wgs84.strip()
            
            # Handle POINT
            if wgs84.startswith("POINT"):
                # POINT (lng lat)
                coords_part = wgs84.split("(")[1].split(")")[0].strip()
                lng, lat = map(float, coords_part.split())
                return Coordinate(lat=lat, lng=lng)
            
            # Handle LINESTRING or MULTIPOINT - take first point
            if "(" in wgs84:
                coords_part = wgs84.split("(")[1].split(")")[0].strip()
                first_coord = coords_part.split(",")[0].strip()
                lng, lat = map(float, first_coord.split())
                return Coordinate(lat=lat, lng=lng)
            
        except (IndexError, ValueError) as e:
            logger.warning(f"Failed to parse WGS84: {wgs84[:50]}... Error: {e}")
        
        return None
    
    def _parse_datetime(self, dt_str: Optional[str]) -> Optional[datetime]:
        """Parse Trafikverket datetime string."""
        if not dt_str:
            return None
        try:
            # Handle format: 2024-01-15T10:30:00.000+01:00
            return datetime.fromisoformat(dt_str.replace("Z", "+00:00"))
        except ValueError:
            return None
    
    def _determine_event_type(self, deviation: dict) -> TrafficEventType:
        """Determine event type from deviation data."""
        message_type = deviation.get("MessageType", "")
        message_code = deviation.get("MessageCode", "")
        icon_id = deviation.get("IconId", "")
        
        # Check message type first
        for key, event_type in self.DEVIATION_TYPE_MAP.items():
            if key.lower() in message_type.lower():
                return event_type
            if key.lower() in message_code.lower():
                return event_type
        
        # Check icon ID
        if icon_id:
            icon_lower = icon_id.lower()
            if "accident" in icon_lower or "olycka" in icon_lower:
                return TrafficEventType.ACCIDENT
            if "roadwork" in icon_lower or "arbete" in icon_lower:
                return TrafficEventType.ROADWORK
            if "weather" in icon_lower or "vad" in icon_lower:
                return TrafficEventType.WEATHER
        
        return TrafficEventType.OTHER
    
    def _parse_situation_response(self, data: dict) -> list[TrafficEvent]:
        """Parse Situation API response into TrafficEvents."""
        events = []
        
        results = data.get("RESPONSE", {}).get("RESULT", [])
        for result in results:
            situations = result.get("Situation", [])
            for situation in situations:
                deviations = situation.get("Deviation", [])
                if isinstance(deviations, dict):
                    deviations = [deviations]
                
                for deviation in deviations:
                    # Get coordinates - try Point.WGS84 first, then Line.WGS84
                    geometry = deviation.get("Geometry", {})
                    wgs84 = geometry.get("Point", {}).get("WGS84", "")
                    if not wgs84:
                        wgs84 = geometry.get("Line", {}).get("WGS84", "")
                    coord = self._parse_coordinate_from_wgs84(wgs84)
                    if not coord:
                        logger.debug(f"Skipping deviation {deviation.get('Id')} - no valid geometry")
                        continue
                    
                    # Build event - use LocationDescriptor or MessageCode as fallback title
                    title = deviation.get("Header") or deviation.get("MessageCode") or "Traffic Event"
                    
                    severity_code = str(deviation.get("SeverityCode", "2"))
                    event = TrafficEvent(
                        id=deviation.get("Id", f"sit_{len(events)}"),
                        event_type=self._determine_event_type(deviation),
                        title=title,
                        description=deviation.get("Message"),
                        location=coord,
                        location_text=deviation.get("LocationDescriptor"),
                        severity=self.SEVERITY_MAP.get(
                            severity_code, TrafficEventSeverity.MEDIUM
                        ),
                        start_time=self._parse_datetime(deviation.get("StartTime")),
                        end_time=self._parse_datetime(deviation.get("EndTime")),
                        road_number=deviation.get("RoadNumber"),
                        source="trafikverket_situation",
                        raw_data=deviation,
                    )
                    events.append(event)
        
        logger.debug(f"Parsed {len(events)} situation events")
        return events
    
    def _parse_road_condition_response(self, data: dict) -> list[TrafficEvent]:
        """Parse RoadCondition API response into TrafficEvents."""
        events = []
        
        results = data.get("RESPONSE", {}).get("RESULT", [])
        for result in results:
            conditions = result.get("RoadCondition", [])
            for condition in conditions:
                # Get coordinates
                wgs84 = condition.get("Geometry", {}).get("WGS84", "")
                coord = self._parse_coordinate_from_wgs84(wgs84)
                if not coord:
                    logger.debug(f"Skipping road condition {condition.get('Id')} - no valid geometry")
                    continue
                
                # Build event
                condition_text = condition.get("ConditionText", "")
                condition_info = condition.get("ConditionInfo", [])
                causes = condition.get("Cause", [])

                # Create description from causes and condition info
                description_parts = []
                if causes:
                    description_parts.append(f"Orsak: {', '.join(causes)}")
                if condition_info:
                    description_parts.append(f"Info: {', '.join(condition_info)}")
                description = ". ".join(description_parts) if description_parts else None

                # Map condition code to severity
                condition_code = condition.get("ConditionCode", 1)
                severity = self._map_condition_code_to_severity(condition_code)

                # If the title is empty or 'Normalt', use 'Väglag' instead
                title = condition_text.strip()
                if not title or title.lower() == "normalt":
                    title = "Väglag"

                event = TrafficEvent(
                    id=condition.get("Id", f"cond_{len(events)}"),
                    event_type=TrafficEventType.ROAD_CONDITION,
                    title=title,
                    description=description,
                    location=coord,
                    location_text=None,
                    severity=severity,
                    start_time=self._parse_datetime(condition.get("StartTime")),
                    end_time=self._parse_datetime(condition.get("EndTime")),
                    road_number=condition.get("RoadNumber") or str(condition.get("RoadNumberNumeric", "")) or None,
                    source="trafikverket_road_condition",
                    raw_data=condition,
                )
                events.append(event)
        
        logger.debug(f"Parsed {len(events)} road condition events")
        return events
    
    async def _make_api_request(self, xml_request: str) -> dict:
        """Make an API request to Trafikverket."""
        headers = {
            "Content-Type": "text/xml",
        }
        
        try:
            client = await get_http_client()
            response = await client.post(
                self.api_url,
                content=xml_request,
                headers=headers,
            )
            response.raise_for_status()
            return response.json()
                
        except httpx.TimeoutException:
            logger.error("Trafikverket API timeout")
            raise TrafikverketError("Trafikverket API timed out")
        except httpx.HTTPStatusError as e:
            logger.error(f"Trafikverket HTTP error: {e.response.status_code}")
            logger.error(f"Response body: {e.response.text[:500]}")
            raise TrafikverketError(
                f"Trafikverket API error: {e.response.status_code}"
            )
        except Exception as e:
            logger.error(f"Trafikverket API error: {e}")
            raise TrafikverketError(f"Trafikverket API failed: {str(e)}")
    
    async def get_traffic_events(
        self, 
        bbox: BoundingBox,
        include_road_conditions: bool = True
    ) -> TrafikverketResponse:
        """
        Get traffic events within a bounding box.
        
        Args:
            bbox: Geographic bounding box to query
            include_road_conditions: Whether to include road condition data
            
        Returns:
            TrafikverketResponse with events
        """
        if not self.api_key:
            logger.warning("No Trafikverket API key configured")
            return TrafikverketResponse(
                events=[],
                total_count=0,
                filtered_count=0,
                api_error="No TRAFIKVERKET_API_KEY configured. Please set it in your .env file.",
            )
        
        # Check cache
        cache_key = {
            "bbox": bbox.model_dump(),
            "include_road_conditions": include_road_conditions,
        }
        cached = cache.get("trafikverket", cache_key)
        if cached:
            return TrafikverketResponse(**cached)
        
        all_events = []
        api_error = None
        
        # Get Situation data (incidents, roadworks)
        try:
            situation_xml = self._build_situation_request(bbox)
            situation_data = await self._make_api_request(situation_xml)
            situation_events = self._parse_situation_response(situation_data)
            all_events.extend(situation_events)
            logger.info(f"Got {len(situation_events)} situation events")
        except TrafikverketError as e:
            api_error = str(e)
            logger.error(f"Failed to get situation data: {e}")
        
        # Get road condition data
        if include_road_conditions:
            try:
                condition_xml = self._build_road_condition_request(bbox)
                condition_data = await self._make_api_request(condition_xml)
                condition_events = self._parse_road_condition_response(condition_data)
                all_events.extend(condition_events)
                logger.info(f"Got {len(condition_events)} road condition events")
            except TrafikverketError as e:
                if not api_error:
                    api_error = str(e)
                logger.error(f"Failed to get road condition data: {e}")
        
        response = TrafikverketResponse(
            events=all_events,
            total_count=len(all_events),
            filtered_count=len(all_events),
            api_error=api_error if not all_events else None,
        )
        
        # Cache the result
        if all_events or not api_error:
            cache.set(
                "trafikverket", 
                cache_key, 
                response.model_dump(), 
                self.cache_ttl
            )
        
        return response
    
    def filter_events_by_corridor(
        self,
        events: list[TrafficEvent],
        route_coords: list[Coordinate],
        buffer_km: float,
    ) -> list[TrafficEvent]:
        """
        Filter events to only those near the route corridor.
        
        Args:
            events: List of events to filter
            route_coords: Route coordinates
            buffer_km: Buffer distance in km
            
        Returns:
            Filtered list of events
        """
        from .routing import RoutingService
        routing = RoutingService()
        
        filtered = []
        for event in events:
            if routing.is_point_near_route(event.location, route_coords, buffer_km):
                filtered.append(event)
        
        logger.info(
            f"Filtered {len(events)} events to {len(filtered)} within {buffer_km}km corridor"
        )
        return filtered
