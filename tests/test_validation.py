"""Tests for input validation."""

import pytest
from pydantic import ValidationError

from app.models.route import (
    Coordinate,
    LocationInput,
    RouteRequest,
    BoundingBox,
)


class TestCoordinate:
    """Tests for Coordinate model."""
    
    def test_valid_coordinate(self):
        """Test creating a valid coordinate."""
        coord = Coordinate(lat=59.33, lng=18.07)
        assert coord.lat == 59.33
        assert coord.lng == 18.07
    
    def test_coordinate_to_tuple(self):
        """Test converting coordinate to tuple."""
        coord = Coordinate(lat=59.33, lng=18.07)
        assert coord.to_tuple() == (59.33, 18.07)
    
    def test_invalid_latitude_too_high(self):
        """Test that latitude > 90 is rejected."""
        with pytest.raises(ValidationError):
            Coordinate(lat=91, lng=0)
    
    def test_invalid_latitude_too_low(self):
        """Test that latitude < -90 is rejected."""
        with pytest.raises(ValidationError):
            Coordinate(lat=-91, lng=0)
    
    def test_invalid_longitude_too_high(self):
        """Test that longitude > 180 is rejected."""
        with pytest.raises(ValidationError):
            Coordinate(lat=0, lng=181)
    
    def test_invalid_longitude_too_low(self):
        """Test that longitude < -180 is rejected."""
        with pytest.raises(ValidationError):
            Coordinate(lat=0, lng=-181)
    
    def test_edge_case_coordinates(self):
        """Test edge case valid coordinates."""
        # North pole
        north = Coordinate(lat=90, lng=0)
        assert north.lat == 90
        
        # South pole
        south = Coordinate(lat=-90, lng=0)
        assert south.lat == -90
        
        # Date line
        east = Coordinate(lat=0, lng=180)
        west = Coordinate(lat=0, lng=-180)
        assert east.lng == 180
        assert west.lng == -180


class TestLocationInput:
    """Tests for LocationInput model."""
    
    def test_location_with_text(self):
        """Test location input with text."""
        loc = LocationInput(text="Stockholm")
        assert loc.text == "Stockholm"
        assert loc.coordinate is None
    
    def test_location_with_coordinate(self):
        """Test location input with coordinates."""
        loc = LocationInput(coordinate=Coordinate(lat=59.33, lng=18.07))
        assert loc.text is None
        assert loc.coordinate.lat == 59.33
    
    def test_location_with_both(self):
        """Test location input with both text and coordinate."""
        loc = LocationInput(
            text="Stockholm",
            coordinate=Coordinate(lat=59.33, lng=18.07)
        )
        assert loc.text == "Stockholm"
        assert loc.coordinate is not None
    
    def test_location_empty_rejected(self):
        """Test that empty location is rejected."""
        with pytest.raises(ValidationError):
            LocationInput()
    
    def test_location_whitespace_text_rejected(self):
        """Test that whitespace-only text is rejected."""
        with pytest.raises(ValidationError):
            LocationInput(text="   ")
    
    def test_text_is_stripped(self):
        """Test that text is stripped of whitespace."""
        loc = LocationInput(text="  Stockholm  ")
        assert loc.text == "Stockholm"


class TestRouteRequest:
    """Tests for RouteRequest model."""
    
    def test_route_request_with_strings(self):
        """Test route request with string locations."""
        req = RouteRequest(origin="Stockholm", destination="Uppsala")
        assert req.origin.text == "Stockholm"
        assert req.destination.text == "Uppsala"
    
    def test_route_request_with_location_inputs(self):
        """Test route request with LocationInput objects."""
        req = RouteRequest(
            origin={"text": "Stockholm"},
            destination={"text": "Uppsala"}
        )
        assert req.origin.text == "Stockholm"
        assert req.destination.text == "Uppsala"
    
    def test_route_request_with_coordinates(self):
        """Test route request with coordinates."""
        req = RouteRequest(
            origin={"coordinate": {"lat": 59.33, "lng": 18.07}},
            destination={"coordinate": {"lat": 59.86, "lng": 17.64}}
        )
        assert req.origin.coordinate.lat == 59.33
        assert req.destination.coordinate.lat == 59.86
    
    def test_route_request_with_buffer(self):
        """Test route request with custom buffer."""
        req = RouteRequest(
            origin="Stockholm",
            destination="Uppsala",
            corridor_buffer_km=10.0
        )
        assert req.corridor_buffer_km == 10.0
    
    def test_route_request_buffer_too_small(self):
        """Test that buffer < 0.1 is rejected."""
        with pytest.raises(ValidationError):
            RouteRequest(
                origin="Stockholm",
                destination="Uppsala",
                corridor_buffer_km=0.05
            )
    
    def test_route_request_buffer_too_large(self):
        """Test that buffer > 50 is rejected."""
        with pytest.raises(ValidationError):
            RouteRequest(
                origin="Stockholm",
                destination="Uppsala",
                corridor_buffer_km=51
            )


class TestBoundingBox:
    """Tests for BoundingBox model."""
    
    def test_valid_bbox(self):
        """Test creating a valid bounding box."""
        bbox = BoundingBox(
            min_lat=59.0,
            max_lat=60.0,
            min_lng=17.0,
            max_lng=19.0
        )
        assert bbox.min_lat == 59.0
        assert bbox.max_lat == 60.0
    
    def test_bbox_expand(self):
        """Test expanding a bounding box."""
        bbox = BoundingBox(
            min_lat=59.0,
            max_lat=60.0,
            min_lng=17.0,
            max_lng=19.0
        )
        expanded = bbox.expand(10)  # 10 km
        
        # Should be roughly 0.09 degrees (10km / 111km per degree)
        assert expanded.min_lat < bbox.min_lat
        assert expanded.max_lat > bbox.max_lat
        assert expanded.min_lng < bbox.min_lng
        assert expanded.max_lng > bbox.max_lng
    
    def test_bbox_expand_respects_limits(self):
        """Test that expand respects coordinate limits."""
        bbox = BoundingBox(
            min_lat=-89.5,
            max_lat=89.5,
            min_lng=-179.5,
            max_lng=179.5
        )
        expanded = bbox.expand(100)  # Large expansion
        
        assert expanded.min_lat >= -90
        assert expanded.max_lat <= 90
        assert expanded.min_lng >= -180
        assert expanded.max_lng <= 180
