from unittest.mock import patch

import pytest

from core.models import Location
from model_bakery import baker
from django.contrib.gis.geos import Point
from django.contrib.gis.db.models.functions import Distance


pytestmark = [pytest.mark.django_db]

token = """
    eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpZCI6IjIiLCJjbGllbnRfaWQiOiIxIiwidXNlcm5hbWUiOiJ3aGl0ZWluc2lkZTE3IiwiZW1haWwiOiJ3aGl0ZWluc2lkZTE3QGdtYWlsLmNvbSIsInBob25lIjoiKzIwMTExMTc1ODg3MyIsImZpcnN0X25hbWUiOiJ3aGl0ZSIsImxhc3RfbmFtZSI6Imluc2lkZSIsImlhdCI6MTc3ODI5MzMwNiwidHlwZSI6InJlZnJlc2giLCJqdGkiOiJlY2YyNTVhMy00YmEwLTQwYWItOTU5MS0zOGU2MTVlMGI0MjEiLCJleHAiOjE3Nzg4OTgxMDYsImF1ZCI6WyJjbGllbnQ6YWxsIl0sImlzcyI6InRheGlfY2xpZW50X2JhY2tlbmRfc2VydmljZSJ9.nFbx3Zf1YOAAGOghwg3DbTZv2ApmCDTaU6vhP-Jek3E
"""

test_data = """
{
  "location_from":   {
      "type": "Feature",
      "geometry": {
        "type": "Point",
        "coordinates": [
          31.2292194,
          30.0641704
        ]
      },
      "bbox": [
        31.2286009,
        30.0635063,
        31.229901,
        30.0646918
      ],
      "properties": {
        "osm_id": 97937693,
        "display_name": "كلية اقتصاد منزلي, حارة العنبه, سوق العصر, السبتية, القاهرة, 11221, مصر",
        "name": "كلية اقتصاد منزلي",
        "category": "amenity",
        "type": "university",
        "osm_value": null,
        "osm_type": "way"
      }
    },
  "location_to": {
      "type": "Feature",
      "geometry": {
        "type": "Point",
        "coordinates": [
          31.2118452,
          30.0260575
        ]
      },
      "bbox": [
        31.2110272,
        30.0245678,
        31.2133197,
        30.0275328
      ],
      "properties": {
        "osm_id": 1498020794,
        "display_name": "Faculty of Engineering, Cairo University , main giza campus, شارع نهضه مصر, بين السرايات, الجيزة, 12612, مصر",
        "name": "Faculty of Engineering, Cairo University , main giza campus",
        "category": "amenity",
        "type": "college",
        "osm_value": null,
        "osm_type": "way"
      }
    }
}
"""


def test_address_search_success(api_as_client):
    address = 'New Cairo'
    url = f'http://localhost:8001/api/v1/core/client/address-search/?address={address}'
    response = api_as_client.get(path=url)
    assert response.status_code == 200
    assert response.json()['type'] == 'FeatureCollection'
    assert response.json()['features'] != []


@patch(
    'core.clients.SearchBarExecutor.route',
    return_value={'price': '52.0', 'geometry':{'coordinates': [[1,2], [2,3], [3,4]]}}
)
def test_trip_prepare_success(mock_search_executor, api_as_client):
    address_from = 'New Cairo'
    url = f'http://localhost:8001/api/v1/core/client/address-search/?address={address_from}'
    response_address_from = api_as_client.get(path=url).json()['features'][0]

    address_to = 'Giza'
    url = f'http://localhost:8001/api/v1/core/client/address-search/?address={address_to}'
    response_address_to = api_as_client.get(path=url).json()['features'][0]
    data= dict(location_from=response_address_from, location_to=response_address_to)
    url = f'http://localhost:8001/api/v1/core/client/trip-prepare/'
    response = api_as_client.post(path=url, data=data, format='json')
    breakpoint()


