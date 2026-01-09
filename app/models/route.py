"""Route-related Pydantic models."""

from typing import Optional, Union
from pydantic import BaseModel, Field, field_validator


class Coordinate(BaseModel):
    """Geographic coordinate."""
    lat: float = Field(..., ge=-90, le=90, description="Latitude")
    lng: float = Field(..., ge=-180, le=180, description="Longitude")
    
    def to_tuple(self) -> tuple[float, float]:
        """Return as (lat, lng) tuple."""
        return (self.lat, self.lng)


class LocationInput(BaseModel):
    """Location input - either text address or coordinates."""
    text: Optional[str] = Field(None, min_length=1, description="Place name or address")
    coordinate: Optional[Coordinate] = Field(None, description="Direct coordinates")
    
    @field_validator('text')
    @classmethod
    def strip_text(cls, v: Optional[str]) -> Optional[str]:
        if v:
            return v.strip()
        return v
    
    def model_post_init(self, __context) -> None:
        """Validate that at least one input is provided."""
        if not self.text and not self.coordinate:
            raise ValueError("Either 'text' or 'coordinate' must be provided")


class RouteRequest(BaseModel):
    """Request to calculate a route with traffic information."""
    origin: Union[str, LocationInput] = Field(
        ..., 
        description="Origin location (text address or LocationInput object)"
    )
    destination: Union[str, LocationInput] = Field(
        ..., 
        description="Destination location (text address or LocationInput object)"
    )
    corridor_buffer_km: Optional[float] = Field(
        None, 
        ge=0.1, 
        le=50, 
        description="Override corridor buffer in km"
    )
    
    @field_validator('origin', 'destination', mode='before')
    @classmethod
    def convert_string_to_location(cls, v):
        """Convert string input to LocationInput."""
        if isinstance(v, str):
            return LocationInput(text=v.strip())
        if isinstance(v, dict):
            return LocationInput(**v)
        return v


class BoundingBox(BaseModel):
    """Geographic bounding box."""
    min_lat: float = Field(..., ge=-90, le=90)
    max_lat: float = Field(..., ge=-90, le=90)
    min_lng: float = Field(..., ge=-180, le=180)
    max_lng: float = Field(..., ge=-180, le=180)
    
    def expand(self, km: float) -> "BoundingBox":
        """Expand bounding box by approximate km distance."""
        # Rough approximation: 1 degree ≈ 111 km
        deg_per_km = 1 / 111
        buffer = km * deg_per_km
        return BoundingBox(
            min_lat=max(-90, self.min_lat - buffer),
            max_lat=min(90, self.max_lat + buffer),
            min_lng=max(-180, self.min_lng - buffer),
            max_lng=min(180, self.max_lng + buffer),
        )


class RouteGeometry(BaseModel):
    """Route geometry and metadata."""
    coordinates: list[Coordinate] = Field(..., description="Route polyline coordinates")
    distance_m: float = Field(..., ge=0, description="Route distance in meters")
    duration_s: float = Field(..., ge=0, description="Estimated duration in seconds")
    bbox: BoundingBox = Field(..., description="Bounding box of the route")


class RouteResponse(BaseModel):
    """Response with route and traffic events."""
    origin: Coordinate = Field(..., description="Resolved origin coordinates")
    origin_name: Optional[str] = Field(None, description="Resolved origin name")
    destination: Coordinate = Field(..., description="Resolved destination coordinates")
    destination_name: Optional[str] = Field(None, description="Resolved destination name")
    route: RouteGeometry = Field(..., description="Route geometry")
    events: list["TrafficEvent"] = Field(default_factory=list, description="Traffic events along route")
    event_count: int = Field(..., description="Total number of events")
    corridor_buffer_km: float = Field(..., description="Corridor buffer used for filtering")


# Import here to avoid circular imports
from .traffic import TrafficEvent
RouteResponse.model_rebuild()
