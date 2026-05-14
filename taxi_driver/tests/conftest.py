from geojson_pydantic import Point, Polygon, GeometryCollection
from phonenumbers import PhoneNumberType, PhoneNumberFormat
from sqlalchemy import text

from db.models import Base

from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession

from db.repo import (
    DriverRepo,
    NotificationRepo,
    AreaRepo,
    get_driver_repo,
    get_notification_repo,
    get_area_repo,
)
from services import bbox_to_polygon_coordinates
from settings import test_settings
import pytest
from faker import Faker

from tests.helpers import create_mobile_number


# async def OLD_get_test_session():
#     async with TESTDBSESSION(bind=test_engine) as session:
#         yield session

# @pytest.fixture
# async def test_db_session():
#     engine = create_async_engine(
#         test_settings.db_url,
#         echo=False,
#     )
#
#     async with engine.begin() as conn:
#         await conn.run_sync(Base.metadata.create_all)
#
#     async with AsyncSession(engine, expire_on_commit=False) as session:
#         async with session.begin():
#             yield session
#
#     async with engine.begin() as conn:
#         await conn.run_sync(Base.metadata.drop_all)
#
#     await engine.dispose()


@pytest.fixture
async def test_db_session():
    engine = create_async_engine(test_settings.db_url, echo=False)

    async with engine.begin() as conn:
        await conn.execute(text("CREATE EXTENSION IF NOT EXISTS postgis;"))
        await conn.run_sync(Base.metadata.create_all)

    async with AsyncSession(engine, expire_on_commit=False) as session:
        await session.begin()  # outer transaction
        await session.begin_nested()  # savepoint — repo commits hit this

        yield session

        await session.rollback()  # rollback everything

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)

    await engine.dispose()


@pytest.fixture
def driver_repo(test_db_session) -> DriverRepo:
    return get_driver_repo(test_db_session)


@pytest.fixture
def notification_repo(test_db_session) -> NotificationRepo:
    return get_notification_repo(test_db_session)


@pytest.fixture
def area_repo(test_db_session) -> AreaRepo:
    return get_area_repo(test_db_session)


@pytest.fixture(params=["country_code", "coords_only"])
def local_lnglat_float(fake, request) -> tuple[str, str] | tuple[str, str, str, str]:
    country_code = request.params.get("country_code", "US")
    coords_only = request.params.get("coords_only", False)
    place = fake.local_latlng(country_code, coords_only)
    if not coords_only:
        lat, lng, other = place
        return (lng, lat) + other
    lat, lng = place
    return lng, lat


@pytest.fixture
def fake(request):
    return Faker()


@pytest.fixture
def geojosn_point(fake):
    lat, lng = map(float, fake.latlng())
    return Point.create(coordinates=(lng, lat)).model_dump(exclude={"bbox"})


@pytest.fixture
def geojosn_polygon(
    fake,
):
    lat, lng = map(float, fake.latlng())
    size = fake.random.uniform(0.01, 1.0)
    coords_as_square = [
        (lng, lat),
        (lng + size, lat),
        (lng + size, lat + size),
        (lng, lat + size),
        (lng, lat),
    ]
    return Polygon.create(coordinates=coords_as_square).model_dump()


@pytest.fixture
def geojosn_geometrycollection(fake, geojosn_point, geojosn_polygon):
    geometries = [
        fake.random.choice(
            [
                geojosn_polygon,
                geojosn_point,
            ]
        )
        for i in range(0, 5)
    ]
    return GeometryCollection.create(geometries=geometries).model_dump()


def _bbox_center(bbox):
    min_lng, min_lat, max_lng, max_lat = bbox
    return ((min_lng + max_lng) / 2, (min_lat + max_lat) / 2)


def _bbox_to_polygon_dict(bbox):
    coords = bbox_to_polygon_coordinates(bbox)
    ring = [coords]  # ring ia list of coords
    return Polygon.create(coordinates=ring).model_dump(exclude={"bbox"})


def _bbox_to_point_dict(bbox):
    coords = _bbox_center(bbox)
    return Point.create(coordinates=coords).model_dump(exclude={"bbox"})


@pytest.fixture()
def prepare_driver(request):
    no = getattr(request, "param", 1)
    if no > 1:
        rows = []
        for i in range(1, no + 1):
            formated_number = create_mobile_number(
                "US", PhoneNumberType.MOBILE, PhoneNumberFormat.E164
            )
            driver_dict = dict(
                name=f"test_driver_{i}",
                phone=formated_number,
                location_id=i,
                is_blocked=False,
            )
            rows.append(driver_dict)
        return rows
    formated_number = create_mobile_number(
        "US", PhoneNumberType.MOBILE, PhoneNumberFormat.E164
    )
    return dict(
        name="test_driver", phone=formated_number, location_id=1, is_blocked=False
    )


@pytest.fixture
def prepare_feature_point(
    fake,
):
    city = fake.city()
    lat, lng = map(float, fake.latlng())
    return {
        "type": "Feature",
        "properties": {
            "place_id": fake.pyint(min_value=1),
            "osm_type": "node",
            "osm_id": fake.pyint(min_value=1),
            "place_rank": 30,
            "category": "amenity",
            "type": "restaurant",
            "importance": fake.random.random(),
            "addresstype": "amenity",
            "name": city,
            "display_name": f"{city} {fake.country()}",
        },
        "bbox": (
            lng,
            lat,
            lng + fake.random.uniform(0.01, 1.0),
            lat + fake.random.uniform(0.01, 1.0),
        ),  # tuple, if it was a list it will fail
        "geometry": Point.create(
            coordinates=(
                lng + fake.random.uniform(0.01, 0.5),
                lat + fake.random.uniform(0.01, 0.5),
            )
        ).model_dump(exclude={"bbox"}),
    }


@pytest.fixture
def bbox(fake):
    lat, lng = map(float, fake.latlng())
    return (
        fake.pyfloat(max_value=lng, min_value=-180),
        fake.pyfloat(max_value=lat, min_value=-90),
        fake.pyfloat(max_value=180, min_value=lng),
        fake.pyfloat(max_value=90, min_value=lat),
    )


@pytest.fixture
def prepare_feature_polygon(request, fake, bbox):
    no = getattr(request, "param", 1)
    data = []
    for _ in range(no):
        polygon_dict = _bbox_to_polygon_dict(bbox)
        city = fake.city()
        row = {
            "type": "Feature",
            "properties": {
                "place_id": fake.pyint(min_value=1),
                "osm_type": "node",
                "osm_id": fake.pyint(min_value=1),
                "place_rank": 30,
                "category": "amenity",
                "type": "restaurant",
                "importance": fake.random.random(),
                "addresstype": "amenity",
                "name": city,
                "display_name": f"{city} {fake.country()}",
            },
            "bbox": bbox,  # tuple, if it was a list it will fail
            "geometry": polygon_dict,
        }
        data.append(row)

    if no > 1:
        return data
    return data.pop()


@pytest.fixture
def trip_request_test_data():
    return {
        "id": 34,
        "status": "process",
        "driver_id": None,
        "client": 1,
        "location_from": {
            "id": 7,
            "type": "Feature",
            "geometry": {"type": "Point", "coordinates": [31.4756825, 30.0277688]},
            "bbox": [31.2200331, 29.7483062, 31.9090054, 30.3209168],
            "properties": {
                "osm_id": 498580491,
                "display_name": "مدينة القاهرة الجديدة, القاهرة, مصر",
                "name": "مدينة القاهرة الجديدة",
                "category": "boundary",
                "type": "administrative",
                "osm_value": None,
                "osm_type": "way",
            },
        },
        "location_to": {
            "id": 12,
            "type": "Feature",
            "geometry": {"type": "Point", "coordinates": [31.1411423, 29.9748143]},
            "bbox": [31.0518063, 29.8270753, 31.3718063, 30.1470753],
            "properties": {
                "osm_id": 1044737936,
                "display_name": "Great Pyramids Inn, شارع ابو الهول السياحي الغربى, كوم الأخضر, الجيزة, 12125, مصر",
                "name": "Great Pyramids Inn",
                "category": "tourism",
                "type": "hotel",
                "osm_value": None,
                "osm_type": "way",
            },
        },
        "price": "941.87",
        "price_currency": "USD",
        "geometry": {
            "type": "LineString",
            "coordinates": [
                [31.475233, 30.027772],
                [31.4747, 30.028514],
                [31.474212, 30.025597],
                [31.470176, 30.025445],
                [31.474562, 30.024328],
                [31.474622, 30.012994],
                [31.469199, 30.005611],
                [31.468242, 29.999667],
                [31.44673, 29.999314],
                [31.430136, 29.991205],
                [31.421979, 29.990986],
                [31.408374, 29.997223],
                [31.406216, 29.999298],
                [31.399689, 29.999652],
                [31.396845, 30.002147],
                [31.390211, 29.996039],
                [31.369827, 29.98805],
                [31.363943, 29.98077],
                [31.359118, 29.978662],
                [31.347071, 29.981078],
                [31.315874, 29.984392],
                [31.289285, 29.993015],
                [31.274794, 29.990695],
                [31.260534, 29.989937],
                [31.247284, 29.992637],
                [31.237828, 29.9925],
                [31.217809, 29.987131],
                [31.210672, 29.986814],
                [31.202966, 29.984611],
                [31.189531, 29.987119],
                [31.182213, 29.985207],
                [31.178888, 29.98311],
                [31.162055, 29.959764],
                [31.154494, 29.955472],
                [31.146896, 29.966901],
                [31.145098, 29.974258],
                [31.142222, 29.97292],
                [31.140944, 29.974817],
            ],
        },
        "created_at": "2026-05-03T22:06:13.581796Z",
        "updated_at": "2026-05-03T22:06:13.581820Z",
    }


# @pytest.fixture
# async def async_client():
#     app.dependency_overrides[get_async_session] = OLD_get_test_session
#     async with AsyncClient(transport=ASGITransport(app), base_url='http://test') as client:
#         yield client
#     app.dependency_overrides.clear()


# @pytest.fixture(scope='session')
# def db_test_session():
#     app.dependency_overrides[get_async_session] = get_test_session
