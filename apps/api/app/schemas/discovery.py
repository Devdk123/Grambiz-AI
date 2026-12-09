"""Schemas for location search and nearby business discovery."""

from enum import Enum
from typing import Literal
from pydantic import BaseModel, Field


class PlaceCategory(str, Enum):
    """Supported POI categories for hyperlocal business discovery."""

    ALL = "all"
    SHOPS = "shops"
    SCHOOLS = "schools"
    HOSPITALS = "hospitals"
    BANKS = "banks"


class LocationCandidate(BaseModel):
    """Normalized geocoding candidate returned by Nominatim."""

    display_name: str
    lat: float = Field(..., ge=-90.0, le=90.0)
    lon: float = Field(..., ge=-180.0, le=180.0)
    place_type: str | None = None
    osm_type: str | None = None
    osm_id: int | None = None
    boundingbox: list[float] | None = None


class LocationSearchResponse(BaseModel):
    """Response payload for location search queries."""

    query: str
    results: list[LocationCandidate]
    cached: bool = False
    attribution: str = "© OpenStreetMap contributors"


class GeoJSONPoint(BaseModel):
    """GeoJSON Point geometry using [longitude, latitude] ordering."""

    type: Literal["Point"] = "Point"
    coordinates: tuple[float, float]


class PlaceProperties(BaseModel):
    """Normalized OpenStreetMap POI metadata."""

    id: str
    name: str
    category: str
    osm_type: str
    osm_id: int
    address: str | None = None
    tags: dict[str, str] = Field(default_factory=dict)


class PlaceFeature(BaseModel):
    """GeoJSON Feature representing a discovered nearby place."""

    type: Literal["Feature"] = "Feature"
    geometry: GeoJSONPoint
    properties: PlaceProperties


class PlaceCollectionMetadata(BaseModel):
    """Query metadata and OpenStreetMap attribution for nearby results."""

    lat: float
    lon: float
    radius_m: int
    category: PlaceCategory
    count: int
    cached: bool = False
    attribution: str = "OpenStreetMap community data (© OpenStreetMap contributors)"


class PlaceFeatureCollection(BaseModel):
    """GeoJSON FeatureCollection of discovered nearby places."""

    type: Literal["FeatureCollection"] = "FeatureCollection"
    features: list[PlaceFeature]
    metadata: PlaceCollectionMetadata
