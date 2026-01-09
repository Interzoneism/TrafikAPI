"""Tests for Trafikverket API request building."""

import pytest

from app.models.route import BoundingBox
from app.models.traffic import TrafficEvent, TrafficEventType, TrafficEventSeverity
from app.services.trafikverket import TrafikverketService


class TestTrafikverketRequestBuilder:
    """Tests for Trafikverket API request XML building."""
    
    @pytest.fixture
    def service(self):
        """Create a TrafikverketService with a test API key."""
        svc = TrafikverketService()
        svc.api_key = "TEST_API_KEY"
        return svc
    
    @pytest.fixture
    def sample_bbox(self):
        """Sample bounding box around Stockholm-Uppsala."""
        return BoundingBox(
            min_lat=59.0,
            max_lat=60.0,
            min_lng=17.0,
            max_lng=19.0
        )
    
    def test_situation_request_contains_api_key(self, service, sample_bbox):
        """Test that situation request contains the API key."""
        xml = service._build_situation_request(sample_bbox)
        assert 'authenticationkey="TEST_API_KEY"' in xml
    
    def test_situation_request_contains_bbox(self, service, sample_bbox):
        """Test that situation request contains the bounding box."""
        xml = service._build_situation_request(sample_bbox)
        
        # Check bbox values are in the request
        assert "17.0 59.0" in xml  # min_lng min_lat
        assert "19.0 60.0" in xml  # max_lng max_lat
    
    def test_situation_request_queries_situation_type(self, service, sample_bbox):
        """Test that request queries the Situation object type."""
        xml = service._build_situation_request(sample_bbox)
        assert 'objecttype="Situation"' in xml
    
    def test_situation_request_includes_required_fields(self, service, sample_bbox):
        """Test that request includes all required fields."""
        xml = service._build_situation_request(sample_bbox)
        
        required_fields = [
            "Deviation.Id",
            "Deviation.Header",
            "Deviation.Message",
            "Deviation.Geometry",
            "Deviation.RoadNumber",
            "Deviation.SeverityCode",
        ]
        
        for field in required_fields:
            assert field in xml, f"Missing field: {field}"
    
    def test_road_condition_request_contains_api_key(self, service, sample_bbox):
        """Test that road condition request contains the API key."""
        xml = service._build_road_condition_request(sample_bbox)
        assert 'authenticationkey="TEST_API_KEY"' in xml
    
    def test_road_condition_request_queries_correct_type(self, service, sample_bbox):
        """Test that road condition request queries the right object type."""
        xml = service._build_road_condition_request(sample_bbox)
        assert 'objecttype="RoadCondition"' in xml


class TestTrafikverketResponseParsing:
    """Tests for parsing Trafikverket API responses."""
    
    @pytest.fixture
    def service(self):
        return TrafikverketService()
    
    def test_parse_point_geometry(self, service):
        """Test parsing POINT WGS84 geometry."""
        wgs84 = "POINT (18.07 59.33)"
        coord = service._parse_coordinate_from_wgs84(wgs84)
        
        assert coord is not None
        assert abs(coord.lat - 59.33) < 0.01
        assert abs(coord.lng - 18.07) < 0.01
    
    def test_parse_linestring_geometry(self, service):
        """Test parsing LINESTRING WGS84 geometry (takes first point)."""
        wgs84 = "LINESTRING (18.07 59.33, 17.64 59.86)"
        coord = service._parse_coordinate_from_wgs84(wgs84)
        
        assert coord is not None
        assert abs(coord.lat - 59.33) < 0.01
        assert abs(coord.lng - 18.07) < 0.01
    
    def test_parse_empty_geometry(self, service):
        """Test parsing empty geometry returns None."""
        assert service._parse_coordinate_from_wgs84("") is None
        assert service._parse_coordinate_from_wgs84(None) is None
    
    def test_parse_invalid_geometry(self, service):
        """Test parsing invalid geometry returns None."""
        assert service._parse_coordinate_from_wgs84("INVALID") is None
        assert service._parse_coordinate_from_wgs84("POINT ()") is None
    
    def test_parse_datetime_valid(self, service):
        """Test parsing valid datetime string."""
        dt = service._parse_datetime("2024-01-15T10:30:00.000+01:00")
        assert dt is not None
        assert dt.hour == 10
        assert dt.minute == 30
    
    def test_parse_datetime_with_z(self, service):
        """Test parsing datetime with Z timezone."""
        dt = service._parse_datetime("2024-01-15T10:30:00Z")
        assert dt is not None
    
    def test_parse_datetime_invalid(self, service):
        """Test parsing invalid datetime returns None."""
        assert service._parse_datetime("invalid") is None
        assert service._parse_datetime("") is None
        assert service._parse_datetime(None) is None


class TestEventTypeMapping:
    """Tests for event type mapping."""
    
    @pytest.fixture
    def service(self):
        return TrafikverketService()
    
    def test_accident_type_mapping(self, service):
        """Test that accident messages are mapped correctly."""
        deviation = {"MessageType": "Accident", "MessageCode": "", "IconId": ""}
        assert service._determine_event_type(deviation) == TrafficEventType.ACCIDENT
    
    def test_roadwork_type_mapping(self, service):
        """Test that roadwork messages are mapped correctly."""
        deviation = {"MessageType": "RoadWork", "MessageCode": "", "IconId": ""}
        assert service._determine_event_type(deviation) == TrafficEventType.ROADWORK
    
    def test_swedish_type_mapping(self, service):
        """Test that Swedish type names are mapped correctly."""
        deviation = {"MessageType": "Olycka", "MessageCode": "", "IconId": ""}
        assert service._determine_event_type(deviation) == TrafficEventType.ACCIDENT
    
    def test_unknown_type_returns_other(self, service):
        """Test that unknown types return OTHER."""
        deviation = {"MessageType": "Unknown", "MessageCode": "", "IconId": ""}
        assert service._determine_event_type(deviation) == TrafficEventType.OTHER
    
    def test_icon_based_type_detection(self, service):
        """Test type detection from icon ID."""
        deviation = {"MessageType": "", "MessageCode": "", "IconId": "accident_icon"}
        assert service._determine_event_type(deviation) == TrafficEventType.ACCIDENT


class TestSituationResponseParsing:
    """Tests for parsing full situation API responses."""
    
    @pytest.fixture
    def service(self):
        return TrafikverketService()
    
    def test_parse_empty_response(self, service):
        """Test parsing empty response."""
        data = {"RESPONSE": {"RESULT": []}}
        events = service._parse_situation_response(data)
        assert events == []
    
    def test_parse_valid_situation(self, service):
        """Test parsing a valid situation response."""
        data = {
            "RESPONSE": {
                "RESULT": [
                    {
                        "Situation": [
                            {
                                "Deviation": [
                                    {
                                        "Id": "test-123",
                                        "Header": "Test Incident",
                                        "Message": "Test description",
                                        "Geometry": {
                                            "Point": {
                                                "WGS84": "POINT (18.07 59.33)"
                                            }
                                        },
                                        "RoadNumber": "E4",
                                        "SeverityCode": "3",
                                        "MessageType": "Accident",
                                        "MessageCode": "",
                                        "IconId": "",
                                    }
                                ]
                            }
                        ]
                    }
                ]
            }
        }
        
        events = service._parse_situation_response(data)
        
        assert len(events) == 1
        event = events[0]
        assert event.id == "test-123"
        assert event.title == "Test Incident"
        assert event.description == "Test description"
        assert event.road_number == "E4"
        assert event.event_type == TrafficEventType.ACCIDENT
        assert event.severity == TrafficEventSeverity.HIGH
    
    def test_skip_deviation_without_geometry(self, service):
        """Test that deviations without geometry are skipped."""
        data = {
            "RESPONSE": {
                "RESULT": [
                    {
                        "Situation": [
                            {
                                "Deviation": [
                                    {
                                        "Id": "test-123",
                                        "Header": "No Location",
                                        "Geometry": {},  # Empty geometry
                                    }
                                ]
                            }
                        ]
                    }
                ]
            }
        }
        
        events = service._parse_situation_response(data)
        assert len(events) == 0
