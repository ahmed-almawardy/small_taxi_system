import json
from collections import namedtuple
from typing import Final

import pytest
from faker import Faker

import phonenumbers
from shapely import from_wkt, Polygon as ShapleyPolygon

from httpx import AsyncClient, ASGITransport
from phonenumbers.phonenumberutil import PhoneNumberFormat

from db.models import Driver, Area, Location
from events.events_schemas import TripRequestSchema
from phonenumbers import PhoneNumberType


from main import app
from schemas import (
    DriverModel,
    GeoAreaRequestModel,
)
from services import get_distance
from tests.helpers import (
    create_mobile_number,
    prepare_notification_data,
)


fake = Faker()
pytestmark = [pytest.mark.anyio]


async def test_health():
    async with AsyncClient(
        transport=ASGITransport(app), base_url="http://test"
    ) as test_app:
        response = await test_app.get("/health")
        assert response.status_code == 200


@pytest.mark.parametrize(
    "region, calling_from, with_format, expected",
    [
        # with format
        ("RU", "EG", True, True),
        ("EG", "US", True, True),
        ("US", "RU", True, True),
        # no format
        ("EG", "RU", False, True),
        ("RU", "EG", False, True),
        ("US", "RU", False, True),
    ],
)
async def test_validate_phone_international_success(
    region, calling_from, with_format, expected
):
    formated_number = create_mobile_number(region, PhoneNumberType.MOBILE, with_format)
    driver_dict = dict(
        name="test_driver", id=1, phone=formated_number, location_id=1, is_blocked=False
    )
    driver_model = DriverModel(**driver_dict)
    assert (driver_model.phone[0] == "+") is expected


@pytest.mark.parametrize(
    "region, with_format",
    [
        # with format
        ("RU", phonenumbers.PhoneNumberFormat.NATIONAL),
        ("EG", phonenumbers.PhoneNumberFormat.NATIONAL),
        ("US", phonenumbers.PhoneNumberFormat.NATIONAL),
        # no format
        ("EG", phonenumbers.PhoneNumberFormat.INTERNATIONAL),
        ("RU", phonenumbers.PhoneNumberFormat.INTERNATIONAL),
        ("US", phonenumbers.PhoneNumberFormat.INTERNATIONAL),
    ],
)
async def test_dict_validate_serialize_phone_success(region, with_format):
    formated_number = create_mobile_number(region, PhoneNumberType.MOBILE, with_format)
    driver_dict = dict(
        name="test_driver", id=1, phone=formated_number, location_id=1, is_blocked=False
    )
    driver_model = DriverModel(**driver_dict)
    assert (driver_model.phone[0] == "+") is True


@pytest.mark.parametrize(
    "region, with_format",
    [
        # with format
        ("RU", phonenumbers.PhoneNumberFormat.NATIONAL),
        ("EG", phonenumbers.PhoneNumberFormat.NATIONAL),
        ("US", phonenumbers.PhoneNumberFormat.NATIONAL),
        # no format
        ("EG", phonenumbers.PhoneNumberFormat.INTERNATIONAL),
        ("RU", phonenumbers.PhoneNumberFormat.INTERNATIONAL),
        ("US", phonenumbers.PhoneNumberFormat.INTERNATIONAL),
    ],
)
async def test_json_validate_serialize_phone_success(region, with_format):
    formated_number = create_mobile_number(region, PhoneNumberType.MOBILE, with_format)
    driver_dict = dict(
        name="test_driver", id=1, phone=formated_number, location_id=1, is_blocked=False
    )
    driver_json = json.dumps(driver_dict)
    driver_model = DriverModel.model_validate_json(driver_json)
    assert (driver_model.phone[0] == "+") is True


@pytest.mark.parametrize(
    "region, with_format",
    [
        # with format
        ("RU", phonenumbers.PhoneNumberFormat.NATIONAL),
        ("EG", phonenumbers.PhoneNumberFormat.NATIONAL),
        ("US", phonenumbers.PhoneNumberFormat.NATIONAL),
        # no format
        ("EG", phonenumbers.PhoneNumberFormat.INTERNATIONAL),
        ("RU", phonenumbers.PhoneNumberFormat.INTERNATIONAL),
        ("US", phonenumbers.PhoneNumberFormat.INTERNATIONAL),
    ],
)
async def test_create_driver_db(region, with_format, driver_repo):
    formated_number = create_mobile_number(region, PhoneNumberType.MOBILE, with_format)
    driver_dict = dict(
        name="test_driver", id=1, phone=formated_number, location_id=1, is_blocked=False
    )
    driverdb, created = await driver_repo.get_create(driver_dict)
    assert created is True, "Driver didn't create"
    assert isinstance(driverdb, Driver) is True, "wrong DB model"


async def test_get_driver_success(driver_repo):
    formated_number = create_mobile_number(
        "US", PhoneNumberType.MOBILE, PhoneNumberFormat.E164
    )
    driver_dict = dict(
        name="test_driver", phone=formated_number, location_id=1, is_blocked=False
    )
    _, __ = await driver_repo.get_create(driver_dict)
    driver_db = await driver_repo.get(phone=formated_number)
    assert isinstance(driver_db, Driver), "Wrong model"
    assert driver_db.phone == driver_dict["phone"], "Wrong model"
    assert driver_db.id == 1, "Wrong model"


async def test_get_driver_wrong_field_none(driver_repo):
    formated_number = create_mobile_number(
        "US", PhoneNumberType.MOBILE, PhoneNumberFormat.E164
    )
    driver_dict = dict(
        name="test_driver", phone=formated_number, location_id=1, is_blocked=False
    )
    _, __ = await driver_repo.get_create(driver_dict)
    driver_db = await driver_repo.get(formated_number=formated_number, foo="bar")
    assert driver_db is None, (
        "formated_number, foo should not be a DB Model fields and should returns None"
    )


@pytest.mark.parametrize("prepare_driver", [10], indirect=True)
async def test_create_bulk_drivers_success(
    driver_repo,
    prepare_driver,
):
    rows = prepare_driver
    drivers = await driver_repo.bulk_create(rows)
    drivers_iter = iter(drivers)
    for input_driver in rows:
        driver_db = next(drivers_iter)
        assert driver_db.location_id == input_driver["location_id"]
        assert driver_db.name == input_driver["name"]
        assert driver_db.phone == input_driver["phone"]


@pytest.mark.parametrize("prepare_driver", [3], indirect=True)
async def test_get_drivers_success(driver_repo, prepare_driver):
    rows = prepare_driver
    created_driversdb = await driver_repo.bulk_create(rows)
    driversdb = await driver_repo.get_all(limit=3, offset=0)
    reversed_driversdb = reversed(driversdb)  # Make ite as instead

    for row, created_driverdb, driverdb in zip(
        rows, created_driversdb, reversed_driversdb
    ):
        assert row["name"] == created_driverdb.name == driverdb.name
        assert row["phone"] == created_driverdb.phone == driverdb.phone


@pytest.mark.parametrize("prepare_driver", [500], indirect=True)
async def test_get_drivers_gen_success(driver_repo, prepare_driver):
    rows = prepare_driver
    await driver_repo.bulk_create(rows)
    batch = 100
    async for driversdb_batch in driver_repo.get_all_gen(
        limit=1000, offset=0, batch=batch
    ):
        assert len(driversdb_batch) == batch


async def test_bulk_create_notification_success(
    notification_repo, driver_repo, prepare_driver
):
    driverdb, _ = await driver_repo.get_create(prepare_driver)

    rows = prepare_notification_data(driverdb=driverdb, no=100)

    notifications = await notification_repo.bulk_create(rows)
    iter_notifications = iter(notifications)
    for row in rows:
        notification = next(iter_notifications)
        assert row["title"] == notification.title
        assert row["body"] == notification.body
        assert row["driver_id"] == notification.driver_id
        assert row["driver_id"] == notification.driver.id


async def test_get_notification_gen_success(
    notification_repo, driver_repo, prepare_driver
):
    driver_db = await driver_repo.create(prepare_driver)
    rows = prepare_notification_data(driver_db, no=500)
    await notification_repo.bulk_create(rows)
    batch_size = 100
    batches = notification_repo.get_all_gen(limit=1000, offset=0, batch=batch_size)

    async for batch in batches:
        assert len(batch) == batch_size


async def test_driver_update_success(driver_repo):
    formated_number = create_mobile_number(
        "US", PhoneNumberType.MOBILE, PhoneNumberFormat.E164
    )
    driver_dict = dict(
        name="test_driver", phone=formated_number, location_id=1, is_blocked=False
    )
    driver_db = await driver_repo.create(driver_dict)
    updated_driver_db = await driver_repo.update(
        item={"id": driver_db.id, "location_id": 2, "is_blocked": True}
    )
    assert updated_driver_db.location_id == 2
    assert updated_driver_db.is_blocked is True


async def tet_driver_delete_success(driver_repo):
    formated_number = create_mobile_number(
        "US", PhoneNumberType.MOBILE, PhoneNumberFormat.E164
    )
    driver_dict = dict(
        name="test_driver", phone=formated_number, location_id=1, is_blocked=False
    )
    driver_db = await driver_repo.create(driver_dict)
    await driver_repo.delete(driver_db.id)
    deleted_driver_db = await driver_repo.get(id=driver_db.id)
    assert deleted_driver_db is None


async def test_notification_create_success(
    prepare_driver,
    notification_repo,
    driver_repo,
):
    driver_dict = prepare_driver
    driver_db = await driver_repo.create(driver_dict)
    notification_dict = prepare_notification_data(
        driver_db,
    )
    notification_db = await notification_repo.create(notification_dict)
    assert notification_db.title == notification_dict["title"]
    assert notification_db.body == notification_dict["body"]
    assert notification_db.driver_id == notification_dict["driver_id"]
    assert notification_db.driver.id == driver_db.id


async def tet_notification_delete_success(
    notification_repo, driver_repo, prepare_driver
):
    driver_dict = prepare_driver
    driver_db = await driver_repo.create(driver_dict)
    notification_dict = prepare_notification_data(driver_db)
    notification_db = await notification_repo.create(notification_dict)
    await notification_repo.delete(notification_db.id)
    deleted_notification_db = await notification_repo.get(id=notification_db.id)
    assert deleted_notification_db is None


async def test_notification_update_success(
    notification_repo, driver_repo, prepare_driver
):
    driver_dict = prepare_driver
    driver_db = await driver_repo.create(driver_dict)
    notification_dict = prepare_notification_data(driver_db)
    notification_db = await notification_repo.create(notification_dict)
    updated_notification_db = await notification_repo.update(
        item={"id": notification_db.id, "is_read": True}
    )
    assert updated_notification_db.is_read is True


async def test_get_notification_success(notification_repo, driver_repo, prepare_driver):
    driver_dict = prepare_driver
    driver_db = await driver_repo.create(driver_dict)
    notification_dict = prepare_notification_data(driver_db)
    notification_db = await notification_repo.create(notification_dict)
    get_notification_db = await notification_repo.get(id=notification_db.id)
    assert get_notification_db.id == notification_db.id
    assert get_notification_db.title == notification_db.title
    assert get_notification_db.body == notification_db.body
    assert get_notification_db.driver.id == driver_db.id


async def test_get_notifications_success(
    notification_repo, driver_repo, prepare_driver
):
    driver_dict = prepare_driver
    driver_db = await driver_repo.create(driver_dict)
    notifications_dicts = prepare_notification_data(driver_db, no=10)
    await notification_repo.bulk_create(notifications_dicts)
    notifications_db = await notification_repo.get_all(limit=10, offset=0)
    reversed_notifications_db = reversed(notifications_db)
    for notifications_dict, reversed_notification_db in zip(
        notifications_dicts, reversed_notifications_db
    ):
        assert notifications_dict["title"] == reversed_notification_db.title
        assert notifications_dict["body"] == reversed_notification_db.body
        assert notifications_dict["driver_id"] == reversed_notification_db.driver.id


async def test_get_notifications_gen_success(
    notification_repo, driver_repo, prepare_driver
):
    driver_dict = prepare_driver
    driver_db = await driver_repo.create(driver_dict)
    notifications_dicts = prepare_notification_data(driver_db, no=500)
    await notification_repo.bulk_create(notifications_dicts)
    batch_size = 100
    notifications_db_gen = notification_repo.get_all_gen(
        limit=1000, offset=0, batch=batch_size
    )

    async for notifications_db_batch in notifications_db_gen:
        assert len(notifications_db_batch) == batch_size


@pytest.mark.parametrize(
    "title, filter_name",
    [
        ("Notification No#1", "title"),
        ("Notification No#1", "title__eq"),
    ],
)
async def test_get_notifications_gen_with_filters_success(
    title, filter_name, notification_repo, driver_repo, prepare_driver
):
    driver_dict = prepare_driver
    driver_db = await driver_repo.create(driver_dict)
    notifications_dicts = prepare_notification_data(driver_db, no=500)
    await notification_repo.bulk_create(notifications_dicts)
    batch_size = 100
    notifications_db_gen = notification_repo.get_all_gen(
        limit=1000, offset=0, batch=batch_size, **{filter_name: title}
    )

    async for notifications_db_batch in notifications_db_gen:
        assert len(notifications_db_batch) == 1
        assert notifications_db_batch[0].title == "Notification No#1"


async def test_get_notifications_gen_with_wrong_filters_success(
    notification_repo, driver_repo, prepare_driver
):
    driver_dict = prepare_driver
    driver_db = await driver_repo.create(driver_dict)
    notifications_dicts = prepare_notification_data(driver_db, no=500)
    await notification_repo.bulk_create(notifications_dicts)
    batch_size = 100
    notifications_db_gen = notification_repo.get_all_gen(
        limit=1000, offset=0, batch=batch_size, foo="bar"
    )

    async for notifications_db_batch in notifications_db_gen:
        assert len(notifications_db_batch) == 0


@pytest.mark.parametrize("prepare_driver", [10], indirect=True)
async def test_driver_bulk_update_success(driver_repo, prepare_driver):
    rows = prepare_driver
    await driver_repo.bulk_create(rows)
    updated_rows = []
    for i in range(1, 11):
        updated_row = dict(
            id=i,
            name=f"updated_test_driver_{i}",
            phone=create_mobile_number(
                "US", PhoneNumberType.MOBILE, PhoneNumberFormat.E164
            ),
            location_id=i + 10,
            is_blocked=True,
        )
        updated_rows.append(updated_row)

    updated_driversdb = await driver_repo.bulk_update(updated_rows)
    reversed_updated_driversdb = reversed(updated_driversdb)
    for updated_row, updated_driver_db in zip(updated_rows, reversed_updated_driversdb):
        assert updated_driver_db.location_id == updated_row["location_id"]
        assert updated_driver_db.name == updated_row["name"]
        assert updated_driver_db.phone == updated_row["phone"]
        assert updated_driver_db.is_blocked == updated_row["is_blocked"]


@pytest.mark.parametrize("prepare_driver", [10], indirect=True)
async def test_driver_bulk_update_create_success(driver_repo, prepare_driver):
    rows = prepare_driver
    await driver_repo.bulk_create(rows)
    updated_rows = []
    for i in range(1, 11):
        updated_row = dict(
            id=i,
            name=f"updated_test_driver_{i}",
            phone=create_mobile_number(
                "US", PhoneNumberType.MOBILE, PhoneNumberFormat.E164
            ),
            location_id=i + 10,
            is_blocked=True,
        )
        updated_rows.append(updated_row)

    new_row = dict(
        id=11,
        name="new_test_driver",
        phone=create_mobile_number(
            "US", PhoneNumberType.MOBILE, PhoneNumberFormat.E164
        ),
        location_id=21,
        is_blocked=False,
    )
    updated_rows.append(new_row)

    updated_driversdb = await driver_repo.bulk_update_create(updated_rows)
    updated_driversdb_iter = iter(updated_driversdb)
    assert len(updated_driversdb) == 11, (
        "Should update 10 existing drivers and create 1 new driver"
    )
    for updated_row in updated_rows:
        updated_driver_db = next(updated_driversdb_iter)
        assert updated_driver_db.location_id == updated_row["location_id"]
        assert updated_driver_db.name == updated_row["name"]
        assert updated_driver_db.phone == updated_row["phone"]
        assert updated_driver_db.is_blocked == updated_row["is_blocked"]


async def test_validate_area_success(prepare_feature_polygon):
    feature_dict = GeoAreaRequestModel.prepare_to_db(prepare_feature_polygon)

    assert isinstance(feature_dict, dict)
    assert isinstance(from_wkt(feature_dict["geometry"]), ShapleyPolygon)
    assert feature_dict["name"] == prepare_feature_polygon["properties"]["name"]
    assert (
        feature_dict["display_name"]
        == prepare_feature_polygon["properties"]["display_name"]
    )


async def test_create_area_success(area_repo, prepare_feature_polygon):
    feature_dict = GeoAreaRequestModel.prepare_to_db(prepare_feature_polygon)
    area = await area_repo.create(feature_dict)
    assert isinstance(area, Area)
    assert area.id == 1


async def test_add_driver_area_success(
    area_repo, driver_repo, prepare_feature_polygon, prepare_driver
):
    feature_dict = GeoAreaRequestModel.prepare_to_db(prepare_feature_polygon)
    area = await area_repo.create(feature_dict)
    prepare_driver["area_id"] = area.id
    driver = await driver_repo.create(prepare_driver)
    assert driver.area_id == area.id == prepare_driver["area_id"]


async def test_add_area_to_driver_success(
    area_repo, driver_repo, prepare_feature_polygon, prepare_driver
):
    driver = await driver_repo.create(prepare_driver)
    area_dict = GeoAreaRequestModel.model_validate(
        prepare_feature_polygon
    ).instance_to_db()
    area_db = await area_repo.create(area_dict)
    driver = await driver_repo.refresh(driver, ["area"])
    driver.area = area_db

    assert driver.area == area_db
    area_db = await area_repo.refresh(area_db, ["drivers"])
    assert area_db.drivers[0] == driver


@pytest.mark.parametrize(
    "prepare_driver, prepare_feature_polygon",
    [
        [2, 3],
    ],
    indirect=True,
)
@pytest.mark.skip("todo Fix")
async def test_filter_by_ploygon_success(
    area_repo, driver_repo, prepare_feature_polygon, prepare_driver
):

    areas_data = prepare_feature_polygon
    drivers_data_iter = iter(prepare_driver)
    drivers, areas = [], []

    for i_, area_data in enumerate(areas_data):
        area_validated_data = GeoAreaRequestModel.model_validate(
            area_data
        ).instance_to_db()
        area = await area_repo.create(area_validated_data)
        areas.append(area)
        if i_ == 3:
            break  # we create only two areas and the third one would be used to find one of those the created area
        driver_data = next(drivers_data_iter)
        driver_data.update(area_id=area.id)
        driver = await driver_repo.create(driver_data)
        drivers.append(driver)


@pytest.mark.skip('no need now')
async def test_event_schema_success(
        trip_request_test_data,
        area_repo
):
    # geometry = {"type": "Point", "coordinates": [31.2257236, 30.022263]}
    # point_used_model_validate = PointGeometry.model_validate(geometry)
    # point_no_model_validate = PointGeometry(**geometry)
    # validation_pass = PointGeometry.to_shapely(geometry)
    model_validated = TripRequestSchema.model_validate(
        trip_request_test_data
    )  # do we need to save to db?

    # Extract BBox of the location_from
    # Send offers to drivers in the same areas
    # when driver is accepted the trip is created and sent to client
    # change the status tripsearchrequest to accepted
    #
    location_from_bbox = model_validated.location_from.bbox
    area_repo.filter_by(
        bbox=location_from_bbox
    )
    breakpoint()


async def test_get_nearest_driver():
    from geopy import distance

    coords = namedtuple('coords', ['lat', 'lon'])

    client_coords_lnglat   =  coords(lat=30.064061,  lon=31.228965)   # Area A

    driver_best_coords     =  coords(lat=30.061728,  lon=31.229534)   # Area A
    driver_second_coords   =  coords(lat=30.060823,  lon=31.228487)   # Area A
    driver_third_coords    =  coords(lat=30.059848,  lon=31.228152)   # Area A

    driver_no_one_coords   =  coords(lat=30.056728,  lon=31.229354)   # Area A Far away
    driver_no_two_coords   =  coords(lat=30.01099,   lon=31.26228)    # Area B Far away * 2
    driver_no_three_coords =  coords(lat=29.612,     lon=31.586)      # Area C Far away * 3

    drivers = [
        driver_best_coords,
        driver_second_coords,
        driver_third_coords,
        driver_no_one_coords,
        driver_no_two_coords,
        driver_no_three_coords,
    ]
    MAX_REDUIS_METERS: Final[int] = 5_00 #m
    min_dis = float('inf')
    blocked_drivers = []
    nearest_driver = None
    nearest_drivers = []
    for driver in drivers:
        cur_meters = get_distance((client_coords_lnglat, driver), units='meters')
        if cur_meters > MAX_REDUIS_METERS:
            blocked_drivers.append((cur_meters, driver))
            continue
        elif cur_meters < min_dis:
            min_dis = cur_meters
            nearest_driver = driver
            nearest_drivers.append((cur_meters, driver))

    expected_order_blocked_drivers = [
        driver_no_one_coords,
        driver_no_two_coords,
        driver_no_three_coords,
    ]
    expected_order_nearest_drivers =[
        driver_best_coords,
        driver_second_coords,
        driver_third_coords,
    ]
    assert nearest_driver == driver_best_coords
    assert len(blocked_drivers) == 3
    for i_, (_, blocked_driver) in enumerate(blocked_drivers):
        assert blocked_driver == expected_order_blocked_drivers[i_]
    for i_, (_, nearest_driver) in enumerate(nearest_drivers):
        assert nearest_driver == expected_order_nearest_drivers[i_]

