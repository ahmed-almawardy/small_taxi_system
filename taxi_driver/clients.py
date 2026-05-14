from typing import Protocol, Any, Optional

from httpx import AsyncClient

from settings import settings


class AreaClient(Protocol):
    async def geocode(self, query: str): ...
    async def reverse_geocode(self, lat: float, lon: float) -> dict: ...


class NominatimClient:
    """
    zoom	address detail
    3	country
    5	state
    8	county
    10	city
    12	town / borough
    13	village / suburb
    14	neighbourhood
    15	any settlement
    16	major streets
    17	major and minor streets
    18	building"""

    def __init__(self):
        self.client = AsyncClient(base_url=settings.nominatim_url)


    async def geocode(self, query: str, **extra_params) -> dict:
        params = {
            "q": query,
            "format": "geojson",
        }
        params.update(extra_params)
        async with self.client as client:
            response = await client.get("/search", params=params)
            response.raise_for_status()
            return response.json()

    async def reverse_geocode(self,
                              lat: float,
                              lng: float,
                              **params) -> dict:
        params_ = {"lat": lat, "lon": lng, "format": "geojson", "zoom": 18}
        params_.update(params)
        response = await self.client.get("/reverse", params=params_)
        response.raise_for_status()
        return response.json()


def get_geo_client() -> NominatimClient:
    """Dependency for getting the PhotonClient instance."""
    return NominatimClient()
