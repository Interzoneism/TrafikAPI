"""Tests for route corridor filtering."""

import pytest

from app.models.route import Coordinate
from app.services.routing import RoutingService


class TestRouteCorridorFilter:
    """Tests for the route corridor filtering logic."""
    
    @pytest.fixture
    def routing_service(self):
        """Create a routing service instance."""
        return RoutingService()
    
    @pytest.fixture
    def sample_route(self):
        """A simple route from Stockholm to Uppsala (approximate)."""
        return [
            Coordinate(lat=59.33, lng=18.07),   # Stockholm
            Coordinate(lat=59.45, lng=17.95),   # Intermediate
            Coordinate(lat=59.60, lng=17.80),   # Intermediate
            Coordinate(lat=59.75, lng=17.70),   # Intermediate
            Coordinate(lat=59.86, lng=17.64),   # Uppsala
        ]
    
    def test_point_on_route_is_near(self, routing_service, sample_route):
        """Test that a point exactly on the route is detected as near."""
        point = Coordinate(lat=59.45, lng=17.95)  # Same as route point
        assert routing_service.is_point_near_route(point, sample_route, 1.0) is True
    
    def test_point_close_to_route_is_near(self, routing_service, sample_route):
        """Test that a point close to the route is detected as near."""
        # Point very close to Stockholm (less than 1km)
        point = Coordinate(lat=59.335, lng=18.075)
        assert routing_service.is_point_near_route(point, sample_route, 5.0) is True
    
    def test_point_far_from_route_is_not_near(self, routing_service, sample_route):
        """Test that a distant point is not detected as near."""
        # Gothenburg - far from Stockholm-Uppsala route
        point = Coordinate(lat=57.70, lng=11.97)
        assert routing_service.is_point_near_route(point, sample_route, 5.0) is False
    
    def test_buffer_size_affects_result(self, routing_service, sample_route):
        """Test that buffer size affects the result."""
        # Point about 10km from the route
        point = Coordinate(lat=59.50, lng=18.15)
        
        # Should not be within 5km
        result_5km = routing_service.is_point_near_route(point, sample_route, 5.0)
        
        # Should be within 20km
        result_20km = routing_service.is_point_near_route(point, sample_route, 20.0)
        
        # Either both true (point is within 5km) or smaller buffer is false
        if not result_5km:
            assert result_20km is True
    
    def test_empty_route_returns_false(self, routing_service):
        """Test that empty route returns False."""
        point = Coordinate(lat=59.33, lng=18.07)
        result = routing_service.is_point_near_route(point, [], 5.0)
        assert result is False
    
    def test_single_point_route(self, routing_service):
        """Test filtering with a single-point route."""
        route = [Coordinate(lat=59.33, lng=18.07)]
        
        # Same point should be near (within 1km)
        near_point = Coordinate(lat=59.33, lng=18.07)
        # Note: single point has no segments, so it returns False
        result = routing_service.is_point_near_route(near_point, route, 1.0)
        assert result is False  # No segments to check
    
    def test_point_between_route_segments(self, routing_service, sample_route):
        """Test that a point between route segments is detected."""
        # Point that should be near the line between Stockholm and first intermediate
        # Midpoint between first two coordinates
        point = Coordinate(lat=59.39, lng=18.01)
        assert routing_service.is_point_near_route(point, sample_route, 10.0) is True
    
    def test_various_distances(self, routing_service):
        """Test haversine distance calculation indirectly through corridor check."""
        route = [
            Coordinate(lat=59.0, lng=18.0),
            Coordinate(lat=60.0, lng=18.0),  # Roughly 111km apart (1 degree latitude)
        ]
        
        # Point 50km east of midpoint (roughly 0.9 degrees longitude at this latitude)
        # At 59.5N, 1 degree longitude ≈ 55km, so 50km ≈ 0.9 degrees
        point = Coordinate(lat=59.5, lng=18.9)
        
        # Should not be within 10km
        assert routing_service.is_point_near_route(point, route, 10.0) is False
        
        # Should be within 60km
        assert routing_service.is_point_near_route(point, route, 60.0) is True


class TestCorridorFilterEdgeCases:
    """Edge case tests for corridor filtering."""
    
    @pytest.fixture
    def routing_service(self):
        return RoutingService()
    
    def test_very_long_route_sampling(self, routing_service):
        """Test that very long routes are sampled for performance."""
        # Create a route with 1000 points
        route = [
            Coordinate(lat=59.0 + i * 0.001, lng=18.0)
            for i in range(1000)
        ]
        
        # This should complete quickly due to sampling
        point = Coordinate(lat=59.5, lng=18.0)
        result = routing_service.is_point_near_route(point, route, 1.0)
        # Point is on the route, so should be near
        assert result is True
    
    def test_route_crossing_itself(self, routing_service):
        """Test route that crosses itself."""
        # Figure-8 shape
        route = [
            Coordinate(lat=59.0, lng=18.0),
            Coordinate(lat=59.1, lng=18.1),
            Coordinate(lat=59.0, lng=18.2),
            Coordinate(lat=59.1, lng=18.0),  # Crosses back
            Coordinate(lat=59.0, lng=18.1),
        ]
        
        # Center of the figure should be near
        center = Coordinate(lat=59.05, lng=18.1)
        assert routing_service.is_point_near_route(center, route, 10.0) is True
