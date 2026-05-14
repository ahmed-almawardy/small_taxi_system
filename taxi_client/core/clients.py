from urllib.parse import urljoin

from django.conf import settings
import requests

from core.serializers import (
    OSRMRouteSerializer,
    AddressGeoJsonModelSerializer,
)
from core.services import encode_params


class QueryHandler:
    def search(
        self, q, **params
    ): ...


class RoutingHandler:
    def route(self, lat1, lon1, lat2, lon2): ...


class ReverseHandler:
    def reverse(self, lon, lat, **params): ...



class NominatimClient(QueryHandler, RoutingHandler, ReverseHandler):
    def __init__(self):
        super().__init__()
        self.__route_serializer = OSRMRouteSerializer
        self.__search_serializer = AddressGeoJsonModelSerializer
        self._headers = {"User-Agent": "TaxiClient/1.0", 'Accept': 'application/json', 'Content-Type': 'application/json'}
        self._client = requests

    def search(self, address: str, **params):
        local_params = {
            "q": address.strip(),
            "format": "geojson",
            "addressdetails": 1,  # break address into block of country, city, code
            "countrycodes": settings.COUNTRIES_CODES,  # to GEORestrict results by the user country code according to  ISO 3166-1alpha2
            "dedupe": 1,  # Sometimes you have several objects in OSM identifying the same place or object in reality. The simplest case is a street being split into many different OSM ways due to different characteristics. Nominatim will attempt to detect such duplicates and only return one match.
            # "polygon_geojson": 1,
            "limit": 15,
            # 'exclude_place_ids' # to ignore some specfic palaces by places_id from
        }
        local_params.update(params)
        response = self._client.get(
            urljoin(settings.NOMINATIM_URL, "search"),
            params=local_params,
            headers={'accept': 'application/json', 'content-type': 'application/json'},
        )
        response.raise_for_status()
        in_data = response.json()
        serializer = self.__search_serializer(data=in_data['features'], many=True)
        serializer.is_valid(raise_exception=True)
        return serializer.data

    def route(self, lon1: float, lat1: float, lon2: float, lat2: float):
        # https://project-osrm.org/docs/v26.4.0/http
        # 'http://router.project-osrm.org/route/v1/driving/polyline(ofp_Ik_vpAilAyu@te@g`E)?overview=false'
        # base = "http://router.project-osrm.org/route/v1/car/{lon1},{lat1};{lon2},{lat2}"
        base = "http://router.project-osrm.org/route/v1/driving/{lon1},{lat1};{lon2},{lat2}"
        url = base.format(lon1=lon1, lat1=lat1, lon2=lon2, lat2=lat2)
        params = {"steps": "false", "overview": "simplified", "geometries": "geojson"}
        params = encode_params(params)
        response = self._client.get(url, headers=self._headers, params=params)
        response.raise_for_status()

        in_data = response.json()
        if in_data and in_data["code"] == "Ok":
            route = in_data["routes"][0]  # always take the first route
            serializer = self.__route_serializer(data=route)
            serializer.is_valid(raise_exception=True)
            return serializer.data
        return {}  # return emtpy dict on fail

    def reverse(self, lon: float, lat: float, **params):
        local_params = {
            "lon": lon,
            "lat": lat,
            "format": "geojson",
            "addressdetails": 1,
            "polygon_geojson": 1,
            "limit": 15,
        }
        local_params.update(params)
        response = self._client.get(
            urljoin(settings.NOMINATIM_URL, "reverse"), params=encode_params(local_params)
        )
        response.raise_for_status()
        data = response.json()
        return data


class SearchBarExecutor:
    """Facade Pattern to integrate search and reverse functionalities"""

    def __init__(self):
        self.query_handler: QueryHandler = (
            NominatimClient()
        )  # works for address suggestions
        self.routes_handler: RoutingHandler = NominatimClient()  # generating route between 2 locations, it can be upgraded to have multiple locations, but for easy of use i took only 2 locations
        self.reverse_handler: ReverseHandler = NominatimClient()

    def set_query_handler(self, query_handler):
        self.query_handler = query_handler

    def set_reverse_handler(self, reverse_handler):
        self.reverse_handler = reverse_handler

    def search(self, q: str, **params):
        return self.query_handler.search(q, **params)

    def route(self, lat1: float, lon1: float, lat2: float, lon2: float):
        return self.routes_handler.route(lat1=lat1, lon1=lon1, lat2=lat2, lon2=lon2)

    def reverse(self, lon: float, lat: float, **params):
        return self.reverse_handler.reverse(lon=lon, lat=lat, **params)
