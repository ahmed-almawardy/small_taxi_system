import datetime
from asyncio import Future

from aiokafka import ConsumerRecord, AIOKafkaProducer
from aiokafka.structs import RecordMetadata
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from db import get_async_session_context
from db.models import Location, Driver, DriverNotification
from db.repo import RepoRegistry, RepoRegistryProtocol, LocationRepo
from events.events_schemas import TripRequestSchema, DriverFoundSchema


async def handle_client_search(
    msg: ConsumerRecord,
    producer: AIOKafkaProducer
):
    async with get_async_session_context() as dbsession:
        registry: RepoRegistryProtocol = RepoRegistry(dbsession)

        print(f"Received: {msg.value}", flush=True)
        validated_msg  = TripRequestSchema.model_validate(msg.value)
        location_repo: LocationRepo  = registry.get_location_repo()
        nearset = await (
            location_repo
            .filter_wkt_area_distance(
                validated_msg.location_from.geometry.wkt,
                2000,
                eager_load=[
                    selectinload(Location.drivers).selectinload(Driver.vehicle)
                ]
            )
        )
        drivers = []
        for location, distance in nearset: # returns only one area!, i need to return by the location distances, i need to save the current driver location
            for driver in location.drivers:
                driver_ob = DriverFoundSchema.model_validate(driver)
                driver_ob.distance=distance
                driver_ob.location=location
                drivers.append(driver_ob.model_dump())

        metadata: Future[RecordMetadata] = await producer.send(
            topic='DRIVERS.TRIP.SEARCH',
            key=f'TripRequest#{validated_msg.id}',
            value=drivers,
            # headers=[("Head1", b"")],
        )
        record_metadata: RecordMetadata = await metadata
        await producer.flush()
        print(f'Done! {record_metadata}', flush=True)




async def handle_trip_canceled(
    msg: ConsumerRecord,
    producer: AIOKafkaProducer
):
    async with get_async_session_context() as dbsession:
        registry: RepoRegistryProtocol = RepoRegistry(dbsession)
        driver_repo = registry.get_driver_repo()
        drivers = await driver_repo.get_all(id__in=msg.value['drivers_ids'])
        now = datetime.datetime.now(datetime.UTC)
        notifications = []
        for driver in drivers:
            driver.is_busy = False
            nt = DriverNotification(
                body='user has canceled the trip, press ready to get new trips',
                title='Trip Canceled',
                sent_at=now,
                driver_id=driver.id
            )
            notifications.append(nt)

        await driver_repo.bulk_instance_create_update(drivers)

        notification_repo = registry.get_notification_repo()
        await notification_repo.bulk_instance_create_update(notifications)
        print('trip was canceled')
