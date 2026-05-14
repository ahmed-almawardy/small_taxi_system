import datetime

import math
from django.contrib.gis.geos import Polygon
from django.db.models import F, Q, Count, Window
from django.db.models.functions.window import RowNumber
from rest_framework.request import Request

from urllib.parse import urlencode

from typing import Any

import requests

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django_otp.plugins.otp_email.models import EmailDevice
from geoip2.webservice import Client as geoip2_Client
from geoip2.errors import PermissionRequiredError, AddressNotFoundError
from django.conf import settings
from django.contrib.gis.geos import LineString, Point
import polyline

from core.models import User, Area, Location, TripRequest, TripStatus, TripRequestOffer, TripOfferStatus
from events.producers import produce
from events.topics import TOPICS


def get_geoip_info(ip: str):
    # https://geolite.info/geoip/v2.1/city/{ip_address}?pretty
    try:
        with geoip2_Client(
            settings.GEOIP_ACCOUNT_ID, settings.GEOIP_LINCENSE_KEY, host="geolite.info"
        ) as client:
            response = client.city(ip)
            return response
    except PermissionRequiredError as e:
        print(e)
    except AddressNotFoundError as e:
        print(e)


# def email_2fa_code(email):
#     ...


class CanNotVerifyException(Exception): ...


def verify_user_otp(otp, user: User = None):
    if not user:
        try:
            user: User | None = cache.get(otp)
        except Exception as e:
            print(f"error verifying user otp token: {e}")
            # todo: logging

    if not user:
        raise CanNotVerifyException("Please use a new verification code")

    # device: EmailDevice = match_token(user, otp)
    device: EmailDevice = EmailDevice.objects.filter(
        user=user, name="email_otp_token"
    ).last()
    able_to_verify, reason = device.verify_is_allowed()
    if not able_to_verify:
        raise CanNotVerifyException(reason)

    return user, device.verify_token(otp)


def send_email_verification(email: str):
    user = get_user_model().objects.filter(email=email).first()
    EmailDevice.objects.filter(user=user, confirmed=False).delete()
    emaildevice: EmailDevice = user.emaildevice_set.create(
        email=email, name="email_otp_token"
    )
    try:
        emaildevice.generate_challenge()
        TEN_MINUTES = 60 * 10
        cache.set(
            emaildevice.token, user, timeout=TEN_MINUTES
        )  # for verifying afterwards
    except (ConnectionError, ConnectionRefusedError) as e:
        print(f"Could connect to server: {e}")
        emaildevice.delete()
        raise
    return


def calculate_line_string(location_from_point: Point, location_to_point: Point):
    return LineString(location_from_point, location_to_point)


def calculate_roughly_distance_between(
    location_from_point: Point, location_to_point: Point
):
    lat1, lon1 = location_from_point
    lat2, lon2 = location_to_point

    def haversine(lat1: float, lon1: float, lat2: float, lon2: float):
        """Core function to convert degrees to radians then calculate and calculate the distance in meters between them
        the shortest distance over the Earth’s surface (a curve, not a straight flat line)
        This is NOT road distance, roads are not straight
        as a fallback if any routing engine is not available.
        """
        R = 6371000  # Earth radius in meters

        lat1 = math.radians(lat1)
        lon1 = math.radians(lon1)
        lat2 = math.radians(lat2)
        lon2 = math.radians(lon2)
        dlat = lat2 - lat1  # change in latitude
        dlon = lon2 - lon1  # change in longitude

        arcsin = (  # This calculates part of the spherical distance (how far apart the points are on a sphere)
            math.sin(dlat / 2) ** 2
            + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
        )
        c = 2 * math.atan2(
            math.sqrt(arcsin), math.sqrt(arcsin - 1)
        )  # the angle between the two points (in radians)
        return R * c  # distance in meters (distance = radius × angle)

    return haversine(lat1=lat1, lon1=lon1, lat2=lat2, lon2=lon2)


def calculate_trip_price(distance_km, duration_minutes):
    return round(
        settings.KM_FARE
        + (distance_km * settings.KM_PRICE)
        + (settings.MINUTE_FARE * duration_minutes),
        2,
    )


def get_distance_km(location_from_point: Point, location_to_point: Point):
    distance_meters = location_from_point.distance(
        location_to_point
    )  # works with geography=True returns distance in meters
    CONVERT_TO_KM = 1000
    return distance_meters / CONVERT_TO_KM


def polyline_to_linestring(ployline_encoded):
    cords = polyline.decode(ployline_encoded)
    return LineString([(lon, lat) for lat, lon in cords])


def get_route_osrm(p1, p2):
    url = f"http://router.project-osrm.org/route/v1/driving/{p1.x},{p1.y};{p2.x},{p2.y}?overview=full&geometries=polyline"

    res = requests.get(url).json()

    route = res["routes"][0]

    return {
        "distance_m": route["distance"],
        "duration_s": route["duration"],
        "geometry": route["geometry"],  # encoded polyline
    }


def encode_params(params: dict[str, Any]):
    return urlencode(params)


def convert_bbox_to_point(bbox: list[float]) -> Point:
    """Convert a bounding box to a point by calculating the center of the box
    we need this for reverse geocoding to get the point from the bbox of the location
    """
    lon1, lat1, lon2, lat2 = bbox
    center_lat = (lat1 + lat2) / 2
    center_lon = (lon1 + lon2) / 2
    return Point(center_lon, center_lat)

def convert_bbox_to_polygon(bbox: list[float]) -> Polygon:
    return Polygon.from_bbox(bbox)


def convert_polygon_coords_to_point(poly_coords: list[tuple[float, float]]) -> Point:
    """Convert a polygon coordinates to a point by calculating the center of the polygon
    we need this for reverse geocoding to get the point from the polygon of the location
    """
    poly_coords = poly_coords[:-1] # remove the last point which is the same as the first point
    lons = [lon for lon, lat in poly_coords]
    lats = [lat for lon, lat in poly_coords]

    center_lat = sum(lats) / len(lats)
    center_lon = sum(lons) / len(lons)
    return Point(center_lon, center_lat)


def get_create_area(area_data) -> Area:
    """Get or create an Area object based on the provided area data. The function checks if an Area with the same OSM ID already exists in the database. If it does, it returns that Area; otherwise, it creates a new Area with the provided data."""
    osm_id = area_data["osm_id"]
    bbox = convert_bbox_to_polygon(area_data['bbox']) if isinstance(area_data['bbox'], list) else area_data['bbox']
    return Area.objects.filter(osm_id=osm_id).first() or Area.objects.create(
        name=area_data["name"],
        type=area_data["type"],
        osm_id=osm_id,
        category=area_data["category"],
        osm_value=area_data.get("osm_value"),
        osm_type=area_data.get("osm_type"),
        geometry=bbox
    )

def get_create_location(location_data: dict) -> Location:
    osm_id = location_data['osm_id']
    return Location.objects.filter(osm_id=osm_id).first() or Location.objects.create(
        name=location_data['name'],
        type=location_data['type'],
        osm_value=location_data.get('osm_value'),
        osm_type=location_data.get('osm_type'),
        category=location_data.get('category'),
        display_name=location_data.get('display_name'),
        geometry=location_data['geometry'],
        osm_id=osm_id,
        area=location_data['area']
    )


def trip_prepare_factory(request: Request) -> dict:
    from core.serializers import AreaGeoJsonModelSerializer, TripRequestSerializer
    from core.clients import SearchBarExecutor

    triprequest_serializer: TripRequestSerializer = TripRequestSerializer(
        data=request.data, context={"request": request}
    )
    triprequest_serializer.is_valid(raise_exception=True)
    lon1, lat1 = triprequest_serializer.validated_data["location_from"]["geometry"].coords
    lon2, lat2 = triprequest_serializer.validated_data["location_to"]["geometry"].coords

    executor = SearchBarExecutor()
    route_data = executor.route(lat1=lat1, lon1=lon1, lat2=lat2, lon2=lon2)
    location_from_bbox = triprequest_serializer.initial_data["location_from"]['bbox']
    location_to_bbox = triprequest_serializer.initial_data["location_to"]['bbox']

    areas = []
    for bbox in [location_from_bbox, location_to_bbox]:
        point: Point = convert_bbox_to_point(bbox)  # to get the area infos
        data_city = executor.reverse(*point.coords, zoom=11,
                                     limit=1)  # for getting the area of the trip, it can be used for better driver search and matching
        city_serializer = AreaGeoJsonModelSerializer(data=data_city['features'][0], context={"request": request})
        city_serializer.is_valid(raise_exception=True)
        area = get_create_area(city_serializer.validated_data)
        areas.append(area)

    validated_data = triprequest_serializer.validated_data
    validated_data.update(
        routing_data=route_data,
        areas=dict(zip(('location_from_area', 'location_to_area'), areas))
    )

    triprequest = triprequest_serializer.create(validated_data)
    return TripRequestSerializer(instance=triprequest).data


def delete_old_data():
    # the trip considered OLD if an hour Passed Away and it not in a DONE Status
    now = datetime.datetime.now(datetime.UTC)
    return TripRequest.objects.alias(
        expirse_at=F('created_at') + settings.ALLOWED_TRIP_WAIT_TIME
    ).filter(
        ~Q(status=TripStatus.DONE),
        expirse_at__lte=now,
        driver_id__isnull=True
    ).delete()


def auto_trip_pending_reject():
    now = datetime.datetime.now(datetime.UTC)
    qs = TripRequest.objects.alias(
        close_at=F('created_at') + settings.AUTO_REJECT_AFTER,
    ).filter(
        status=TripStatus.PENDING,
        close_at__lte=now,
    )
    rejected = qs.update(
        status=TripStatus.REJECTED
    )
    # kafka_send_trip_rejected(qs)
    return rejected


def before_trip_prepare(client):
    qs = TripRequest.objects.filter(
        status=TripStatus.PENDING, client=client
    ).alias(
        client_pending_count=Window(partition_by=[F('client')], order_by='-id', expression=RowNumber())
    ).filter(
        client_pending_count__gte=2,
    ).order_by(
        'id'
    ).values_list('id', flat=True)
    TripRequest.objects.filter(id__in=qs).update(status=TripStatus.REJECTED)


def after_offer_accepted(
    offer_id: int,
    trip_request_id: int
):
    TripRequestOffer.objects.exclude(
        id=offer_id
    ).filter(
        trip_request_id=trip_request_id
    ).update(
        status=TripOfferStatus.REJECTED
    )
    TripRequest.objects.filter(
        id=trip_request_id
    ).update(
        status=TripStatus.ACCEPTED
    )


def after_trip_status_changed(trip_request_id: int, status):
    trip_request =  TripRequest.objects.get(id=trip_request_id)
    match status:
        case TripStatus.DONE:
            print('Trip Done')
        case TripStatus.STARTED:
            print('Trip Started')
        case TripStatus.CANCELED:
            print('Trip Canceled')
            trip_request.offers.update(status=TripOfferStatus.REJECTED)
            produce(
                topic='TRIP.CANCELED',
                data={'drivers_ids': tuple(trip_request.offers.values_list('driver_id', flat=True))},

            )
