"""Application configuration loaded from environment variables."""

from functools import lru_cache
from pydantic_settings import BaseSettings
from pydantic import Field


class Settings(BaseSettings):
    """Application settings from environment variables."""
    
    # Trafikverket API
    trafikverket_api_key: str = Field(
        default="",
        description="API key for Trafikverket Open API"
    )
    trafikverket_api_url: str = Field(
        default="https://api.trafikinfo.trafikverket.se/v2/data.json",
        description="Trafikverket API endpoint"
    )
    
    # Routing service
    routing_provider: str = Field(
        default="osrm",
        description="Routing provider: osrm"
    )
    osrm_api_url: str = Field(
        default="https://router.project-osrm.org",
        description="OSRM routing API base URL"
    )
    
    # Geocoding service  
    geocoding_provider: str = Field(
        default="nominatim",
        description="Geocoding provider: nominatim"
    )
    nominatim_api_url: str = Field(
        default="https://nominatim.openstreetmap.org",
        description="Nominatim geocoding API base URL"
    )
    nominatim_user_agent: str = Field(
        default="TrafikAPI/1.0",
        description="User agent for Nominatim requests"
    )
    
    # Cache settings (TTL in seconds)
    cache_geocode_ttl: int = Field(
        default=86400,  # 24 hours
        description="TTL for geocoding cache"
    )
    cache_routing_ttl: int = Field(
        default=3600,  # 1 hour
        description="TTL for routing cache"
    )
    cache_trafikverket_ttl: int = Field(
        default=300,  # 5 minutes
        description="TTL for Trafikverket data cache"
    )
    
    # Route corridor filtering
    corridor_buffer_km: float = Field(
        default=5.0,
        description="Buffer distance in km around route for filtering events"
    )
    
    # Application settings
    app_name: str = Field(default="TrafikAPI")
    debug: bool = Field(default=False)
    
    model_config = {
        "env_file": ".env",
        "env_file_encoding": "utf-8",
        "case_sensitive": False,
    }


@lru_cache()
def get_settings() -> Settings:
    """Get cached settings instance."""
    return Settings()
