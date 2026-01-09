"""Traffic event Pydantic models."""

from datetime import datetime
from enum import Enum
from typing import Optional
from pydantic import BaseModel, Field

from .route import Coordinate


class TrafficEventType(str, Enum):
    """Types of traffic events from Trafikverket."""
    ACCIDENT = "accident"
    ROADWORK = "roadwork"
    OBSTRUCTION = "obstruction"
    WEATHER = "weather"
    ROAD_CONDITION = "road_condition"
    TRAFFIC_MESSAGE = "traffic_message"
    OTHER = "other"


class TrafficEventSeverity(str, Enum):
    """Severity levels for traffic events."""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class TrafficEvent(BaseModel):
    """Traffic event/incident along a route."""
    id: str = Field(..., description="Unique event identifier")
    event_type: TrafficEventType = Field(..., description="Type of event")
    title: str = Field(..., description="Event title/headline")
    description: Optional[str] = Field(None, description="Detailed description")
    location: Coordinate = Field(..., description="Event location")
    location_text: Optional[str] = Field(None, description="Human-readable location")
    severity: TrafficEventSeverity = Field(
        default=TrafficEventSeverity.MEDIUM,
        description="Event severity"
    )
    start_time: Optional[datetime] = Field(None, description="Event start time")
    end_time: Optional[datetime] = Field(None, description="Expected end time")
    road_number: Optional[str] = Field(None, description="Affected road number")
    source: str = Field(default="trafikverket", description="Data source")
    raw_data: Optional[dict] = Field(None, description="Original API response data")
    
    def to_marker_dict(self) -> dict:
        """Convert to dict suitable for map marker."""
        return {
            "id": self.id,
            "lat": self.location.lat,
            "lng": self.location.lng,
            "type": self.event_type.value,
            "title": self.title,
            "description": self.description or "",
            "severity": self.severity.value,
            "location_text": self.location_text or "",
            "road_number": self.road_number,
        }


class TrafikverketResponse(BaseModel):
    """Wrapper for Trafikverket API response."""
    events: list[TrafficEvent] = Field(default_factory=list)
    total_count: int = Field(default=0)
    filtered_count: int = Field(default=0)
    api_error: Optional[str] = Field(None)
