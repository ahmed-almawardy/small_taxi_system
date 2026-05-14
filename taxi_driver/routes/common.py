from typing import Annotated, TypeAlias

from fastapi import APIRouter, Depends, Query, HTTPException, Path
from sqlalchemy.orm import selectinload
from starlette.responses import JSONResponse
from starlette.status import HTTP_404_NOT_FOUND, HTTP_400_BAD_REQUEST

from clients import get_geo_client, NominatimClient
from db.models import Driver, Location
from db.repo import RepoRegistry, RepoRegistryProtocol
from schemas import (
    DriverCreateModel,
    DriverCreateReadModel,
    PaginatedResponseModel,
    GeoAreaRequestModel,
    AreaDriverModelRead,
    AreaInDriverRead, LocationUpdateInSchema, GeoLocationRequestModel, LocationReadSchema, PUTDriverVehicle,
    ReadVehicleSchema,
)
from services import generate_paginated_dict, poi_to_areadb

type Offset = Annotated[int, Query(..., ge=0, le=1000)]
type Limit = Annotated[int, Query(..., ge=1, le=1000)]
type Repo_Registry = Annotated[RepoRegistryProtocol, Depends(RepoRegistry)]
type Nominatim_Client = Annotated[NominatimClient, Depends(get_geo_client)]


driver_router = APIRouter(
    prefix="/drivers",
    tags=["drivers"],
)


@driver_router.post(
    "/",
    response_model=DriverCreateReadModel,
)
async def post_driver(
    body: DriverCreateModel,
    register: Repo_Registry,
):
    return await register.get_driver_repo().add(body.model_dump())


@driver_router.get("/", response_model=PaginatedResponseModel[AreaDriverModelRead])
async def get_drivers(
    limit: Limit,
    offset: Offset,
    registry: Repo_Registry
):
    driver_repo = registry.get_driver_repo()
    return generate_paginated_dict(
        await driver_repo.count(),
        await driver_repo.get_all(
            limit,
            offset,
            eager_load=[
                selectinload(Driver.location).selectinload(Location.area),
            ]),
        limit,
        offset,
    )


@driver_router.put(
    "/{driver_id}/area", status_code=200, response_model=AreaDriverModelRead
)
async def put_driver_area(
    driver_id: int,
    body: GeoAreaRequestModel,
    registry: Repo_Registry
):
    driver_repo = registry.get_driver_repo()
    area_repo = registry.get_area_repo()

    area_to_db = body.instance_to_db()
    area_db, created = await area_repo.get_create(area_to_db)
    driver: Driver = await driver_repo.get(id=driver_id, eager=["area"])
    driver.area = area_db
    await driver_repo.add_to_session_commit(driver)
    return driver

@driver_router.put(
    '/{driver_id}/vehicle',
    response_model=ReadVehicleSchema
)
async def put_vehicle_driver(
    body: PUTDriverVehicle,
    register: Repo_Registry,
    driver_id: int = Path(ge=1),
):
    driver_repo = register.get_driver_repo()
    existed = await driver_repo.exists(id=driver_id)

    if not existed:
        raise HTTPException(
            status_code=HTTP_404_NOT_FOUND,
            detail={
                'driver': 'not found!'
            }
        )

    vehicle_repo = register.get_vehicle_repo()

    body.driver_id = driver_id
    vehicle_db = await vehicle_repo.add(body.model_dump())
    return vehicle_db

location_router = APIRouter(prefix='/location', tags=['location'])


@location_router.post(
    '/update',
    status_code=200,
    response_model=LocationReadSchema
)
async def driver_location_update(
    body: LocationUpdateInSchema,
    registry: Repo_Registry,
    geo_client: Nominatim_Client,
):
    driver_repo = registry.get_driver_repo()
    # query db before api
    lat, lng, driver_id = body.model_dump().values()

    driver = await driver_repo.get(id=driver_id)
    if not driver:
        raise HTTPException(status_code=HTTP_404_NOT_FOUND, detail={'driver': 'not found'})

    geo_location = await geo_client.reverse_geocode(lng=lng, lat=lat, zoom=18) # getting poi info
    if 'features' not in geo_location:
        return {
            'status': False
        }
    area_repo = registry.get_area_repo()
    location_repo = registry.get_location_repo()

    area_to_db                = await poi_to_areadb(lat=lat, lng=lng, geo_client=geo_client)
    geo_location              = geo_location['features'][0]
    location_to_db            = GeoLocationRequestModel.prepare_to_db(geo_location)
    area_db, created          = await area_repo.get_create(area_to_db)
    location_to_db['area_id'] = area_db.id
    location_db, created      = await location_repo.get_create(location_to_db)
    await location_repo.refresh(location_db, ['area'])
    driver.location_id = location_db.id
    await driver_repo.add_to_session_commit(driver)

    return location_db


@location_router.get(
    '/',
    response_model=PaginatedResponseModel[LocationReadSchema]
)
async def get_locations(
    limit: Limit,
    offset: Offset,
    area_id: Annotated[int, Query(...,ge=1)],
    registry: Repo_Registry
):
    location_repo = registry.get_location_repo()
    totals = await location_repo.count(area_id=area_id)
    items = await  location_repo.get_all(
        limit=limit,
        offset=offset,
        eager_load=[Location.area],
        area_id=area_id
    )
    return generate_paginated_dict(totals=totals, items=items, limit=limit, offset=offset)

area_router = APIRouter(prefix="/area", tags=["area"])


@area_router.get(
    "/search",
    status_code=200,
    response_model=dict,
    response_class=JSONResponse,
)
async def post_drivers_areas(
    area_text: Annotated[str, Query(..., min_length=1, max_length=255)],
    area_client: Annotated[NominatimClient, Depends(get_geo_client)],
):
    return await area_client.geocode(
        area_text, zoom=11, limit=1, format="geojson", polygon_geojson=1
    )


@area_router.get(
    "/", response_model=PaginatedResponseModel[AreaInDriverRead], status_code=200
)
async def get_db_areas(
    limit: Limit,
    offset: Offset,
    registry: Repo_Registry,
):
    area_repo = registry.get_area_repo()
    return generate_paginated_dict(
        await area_repo.count(),
        await area_repo.get_all(limit=limit, offset=offset),
        limit,
        offset,
    )

