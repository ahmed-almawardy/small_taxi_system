from decimal import Decimal
from typing import Optional, Annotated

from geojson_pydantic.features import Props
from pydantic import BaseModel, ConfigDict, PlainSerializer, BeforeValidator
from datetime import datetime

from shapely.geometry import shape
from shapely import Point as ShapelyPoint, from_wkt, from_wkb
from geojson_pydantic import Point as GeoPoint, Feature

from schemas import GeoLocationRequestModel


class PointGeometry(Feature[GeoPoint, Props]):
    @classmethod
    def to_shapely(cls, value):
        return shape(value)

    def to_db(self):
        return self.geometry.wkt



class LocationSchema(GeoLocationRequestModel):
    id: Optional[int]= None


class TripRequestSchema(BaseModel):
    id: int
    status: str
    driver_id: int | None = None
    client: int
    location_from: LocationSchema
    location_to: LocationSchema
    created_at: datetime
    updated_at: datetime
    price: Decimal
    price_currency: str
    # geometry: LineString


class AreaFoundSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    name : str
    osm_id: int
    osm_type: Optional[str] = None
    osm_key: Optional[str] = None
    osm_value: Optional[str] = None


class LocationFoundSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    category : str
    addresstype : str
    name : str
    place_id: int
    osm_id: int
    geometry:Annotated[str, BeforeValidator(lambda x: from_wkb(x.data).wkt)]


class DriverVehicleFoundSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    model: str
    tier: str
    number: str


class DriverFoundSchema(BaseModel):
    model_config = ConfigDict(
        from_attributes=True,
        validate_assignment=True
    )

    id: int
    location: LocationFoundSchema
    vehicle: DriverVehicleFoundSchema
    name: str
    phone: str
    distance: Optional[float] = None
