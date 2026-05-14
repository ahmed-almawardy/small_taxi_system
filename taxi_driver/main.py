import asyncio
from contextlib import asynccontextmanager

import uvicorn
from aiokafka import AIOKafkaProducer, AIOKafkaConsumer

from fastapi import FastAPI
from pydantic import BaseModel

from events.consumers import kafka_consumer_factory, start_consume
from events.producers import kafka_producer_factory
from events.handlers import handle_client_search, handle_trip_canceled
from routes.common import driver_router, area_router, location_router
from sentry import integrate_sentry

from settings import settings

from sentry_sdk.integrations.asgi import SentryAsgiMiddleware


@asynccontextmanager
async def lifespan(app: FastAPI):
    integrate_sentry()
    producer_1: AIOKafkaProducer = await kafka_producer_factory(client_id='Driver_Producer_1')
    consumer_1: AIOKafkaConsumer = await kafka_consumer_factory(group_id='trip_search_group')
    client_search_consumer_1 = asyncio.create_task(
        start_consume(
            consumer_1,
            topics=['TRIP.SEARCH', 'TRIP.CANCELED'],
            handlers=[handle_client_search, handle_trip_canceled],
            producer=producer_1
        )
    )
    try:
        yield
    finally:
        client_search_consumer_1.cancel()
        await producer_1.stop()
        await consumer_1.stop()
        try:
            await client_search_consumer_1
        except asyncio.CancelledError:
            pass


app = FastAPI(lifespan=lifespan, debug=settings.app_debug)

app.add_middleware(SentryAsgiMiddleware)

app.include_router(driver_router)
app.include_router(area_router)
app.include_router(location_router)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/")
def index():
    return {"api": "/docs"}


class User(BaseModel):
    name: str
    age: int = 50


class Customer(BaseModel):
    title: str


def main():
    uvicorn.run(
        "main:app",
        port=settings.app_port,
        host=settings.app_listen,
        workers=settings.app_workers_count,
        reload=settings.app_reload,
    )


if __name__ == "__main__":
    main()
