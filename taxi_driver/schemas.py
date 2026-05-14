from __future__ import annotations

from datetime import datetime
from typing import Annotated, Generic, TypeVar, Any, Optional

from geojson_pydantic.features import Geom
from pydantic import BaseModel, Field, ConfigDict

from geojson_pydantic import Feature, Polygon, Point
from shapely.geometry import shape
from pydantic import BeforeValidator
from shapely import from_wkb
from shapely.geometry import mapping

from db.models import Tiers
from services import make_driver_phone


T = TypeVar("T", bound=BaseModel)


class DriverNotificationModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    driver_id: int
    title: str
    body: str
    is_read: bool
    sent_at: datetime


class NotificationModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    driver_id: int
    driver: DriverModel
    title: str
    body: str
    is_read: bool
    sent_at: datetime


DriverPhoneEG = make_driver_phone("EG")
DriverPhoneRU = make_driver_phone("RU")
DriverPhoneUS = make_driver_phone("US")
DriverPhone = DriverPhoneRU | DriverPhoneEG | DriverPhoneUS


class DriverModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: Annotated[int, Field(description="valid driver id", gt=0)]
    phone: DriverPhone
    name: Annotated[str, Field(description="valid driver name")]
    is_blocked: Annotated[bool, Field(description="is driver blocked in the app")]
    location_id: Annotated[
        Annotated[int, Field(description="assigned location id", gt=0)], None
    ] = None
    notifications: Annotated[list[NotificationModel], None] = None


class DriverCreateModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    phone: DriverPhone
    name: Annotated[str, Field(description="valid driver name")]


class DriverAreaPUTModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    osm_id: int
    category: str
    type: str
    name: str
    display_name: str
    # bbox: Polygon


class DriverCreateReadModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: Annotated[int, Field(description="valid driver id")]
    phone: Annotated[DriverPhone, Field(description="valid driver phone")]
    name: Annotated[str, Field(description="valid driver name")]
    is_blocked: Annotated[bool, Field(description="is driver blocked in the app")]


class DriverModelRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: Annotated[int, Field(description="valid driver id")]
    phone: Annotated[DriverPhone, Field(description="valid driver phone")]
    name: Annotated[str, Field(description="valid driver name")]
    is_blocked: Annotated[bool, Field(description="is driver blocked in the app")]
    notifications: Annotated[list[DriverNotificationModel], None] = None
    area_id: int | None = None




class CreateVehicleSchema(BaseModel):
    model_config = ConfigDict(
        validate_assignment=True,
    )
    model: str
    number: str
    color: str
    tier: Tiers
    driver_id: Optional[int] = True


class ReadVehicleSchema(CreateVehicleSchema):
    model_config = ConfigDict(
        validate_assignment=True,
        from_attributes=True
    )
    id : int
    driver_id: int
    tier: str

type PUTDriverVehicle = CreateVehicleSchema



class PaginatedResponseModel(BaseModel, Generic[T]):
    total: int
    limit: int
    offset: int
    items: list[T]


class FeatureFlat(Feature[Geom, dict]):
    @classmethod
    def prepare_to_db(cls, raw_feature_python) -> dict[str, Any]:
        model = cls.model_validate(raw_feature_python)
        raw_dict = model.model_dump(
            exclude={
                "id",
            }
        )
        raw_dict.update(
            **raw_dict.pop("properties"), geometry=shape(model.model_dump()).wkt
        )
        return raw_dict

    def instance_to_db(self) -> dict[str, Any]:
        raw_dict = self.model_dump(
            exclude={
                "id",
            }
        )
        raw_dict.update(
            **raw_dict.pop("properties"), geometry=shape(self.model_dump()).wkt
        )
        return raw_dict


class GeoLocationRequestModel(FeatureFlat[Point]): ...


class GeoAreaRequestModel(FeatureFlat[Polygon]): ...


class AreaBriefRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    osm_id: int



class AreaInDriverRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    osm_id: int
    osm_type: Optional[str] = None
    osm_key: Optional[str] = None
    osm_value: Optional[str] = None
    bbox: list[float]
    geometry: Annotated[
        Polygon,
        BeforeValidator(
            func=lambda v: mapping(from_wkb(v.data)),
        ),
    ]



class LocationReadSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    osm_id: int
    place_id: int
    name: str
    osm_type: str
    category: Optional[str] = None
    addresstype: Optional[str] = None
    area: AreaBriefRead



class AreaDriverModelRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: Annotated[int, Field(description="valid driver id")]
    phone: Annotated[DriverPhone, Field(description="valid driver phone")]
    name: Annotated[str, Field(description="valid driver name")]
    is_blocked: Annotated[bool, Field(description="is driver blocked in the app")]
    # area: Annotated[
    #     Optional[AreaInDriverRead],
    #     Field(description="area of user to work"),
    # ] = None
    location: Optional[LocationReadSchema] = None




class LocationUpdateInSchema(BaseModel):
    lat: float
    lng: float
    driver_id: Annotated[int, Field(ge=1)]
