from collections import namedtuple
from typing import Annotated, Any, Sequence, Optional

import phonenumbers
from aiokafka.structs import ConsumerRecord
from pydantic_extra_types.phone_numbers import PhoneNumberValidator
from shapely.geometry import Polygon, Point
from sqlalchemy.orm import DeclarativeBase
from typing_extensions import TypeVar
from geopy import distance

from settings import settings


async def find_area_drivers(geometry: Polygon | Point): ...


def make_driver_phone(default_region: str) -> Any:
    return Annotated[
        str | phonenumbers.PhoneNumber,
        PhoneNumberValidator(
            number_format="E164",
            supported_regions=settings.allowed_phone_regions,
            default_region=default_region,
        ),
    ]


async def add_driver_notifications(driver, notifications_rows: list[dict]):
    driver.notifications.extend(notifications_rows)


def coordinates_to_bbox(coordinates):
    min_x, min_y = float("inf"), float("inf")
    max_x, max_y = float("-inf"), float("-inf")

    for coord in coordinates:
        min_x = min(min_x, coord[0])  # mini: lng
        min_y = min(min_y, coord[1])  # mini: lat

        max_x = max(max_x, coord[0])  # max: lat
        max_y = max(max_y, coord[1])  # max: lat

    return (
        min_x,
        min_y,  # min_lng, min_lat,
        max_x,
        max_y,  # max_lng, max_lat
    )


def polygon_to_bbox(polygon: Polygon):
    return polygon.bounds


def bbox_to_polygon_coordinates(bbox):
    """
    T = TypeVar('T', float, Decimal)
    returns only one ring polygon coordinates
    :param bbox: list[T]
    :return: list[tuple[T,T]]
    """
    min_lng, min_lat, max_lng, max_lat = bbox

    return [  # one ring
        (min_lng, min_lat),  # bottom-left
        (max_lng, min_lat),  # bottom-right
        (max_lng, max_lat),  # top-right
        (min_lng, max_lat),  # top-left
        (min_lng, min_lat),  # close polygon (optional but common)
    ]


T = TypeVar("T", bound=DeclarativeBase)


def generate_paginated_dict(totals: int, items: Sequence[T], limit: int, offset: int):
    return {"total": totals, "items": items, "limit": limit, "offset": offset}


def get_utm_zone_by(lng: float):
    """returns EPSG utm zone for a longitude"""
    return (lng+180) / 6 + 1


async def poi_to_areadb(
    lng, lat, geo_client
):
    from schemas import GeoAreaRequestModel
    response = await geo_client.reverse_geocode(
        lat=lat, lng=lng, zoom=9 # city ?? or state??
        ,polygon_geojson = 1,
    )
    response = response['features'][0]
    area_db_data = GeoAreaRequestModel.prepare_to_db(response)
    return area_db_data



type Coordinate  = tuple[float, float]
type Coordinates = tuple[Coordinate, Coordinate, *tuple[Coordinate, ...]]

def get_distance(
    coords: Coordinates,
    units='meters'
) -> Optional[float]:
    """
    coords = [ (1,3), (2,3), .....  ]
    :param   coords: list of (y,x) [lat, lon] coordinates list
    :param   units:  units to calculate the distance in
    :return: float   distance in float
    """
    return getattr(distance.geodesic(*coords), units, None)



def get_distance_nearest_atmax(
    from_coords: Coordinate,
    coords: Coordinates,
    top_nearest: Optional[int] = None,
    max_in_meters: Optional[int] = None
):
    if not from_coords or not coords: return []
    coords_len = len(coords)
    top_nearest =  coords_len - 1 if top_nearest and top_nearest >= coords_len else top_nearest
    min_dis = float('inf')
    nearest_coords = []
    distances_rows = []
    distance_row = namedtuple('distance_row', ['coordinates', 'meters'])
    for i_ in range(coords_len):
        coord = coords[i_]
        cur_meters = get_distance((from_coords, coord), units='meters')
        distance_coord = distance_row(coord, cur_meters)
        if top_nearest and (i_ + 1) >= top_nearest: return nearest_coords
        if max_in_meters and cur_meters > max_in_meters:
            # blocked_drivers.append((cur_meters, driver))
            continue
        elif top_nearest and cur_meters < min_dis:
            min_dis = cur_meters
            nearest_coords.append(distance_coord)
        distances_rows.append(distance_coord)
    return distances_rows


# def get_bbox_utm_zone(bbox: list[float]):
#     from pyproj.aoi import AreaOfInterest
#     from  pyproj.database import query_utm_crs_info
#     return query_utm_crs_info(
#         datum='WGS 84',
#         area_of_interest=AreaOfInterest(*bbox)
#     )[0].code
