from collections import defaultdict
from functools import lru_cache

from typing import Optional, Any, Sequence

from confluent_kafka import Producer
from django.conf import settings
from msgspec import msgpack
import logging

from events.topics import TOPICS

mylogger = logging.getLogger()
mylogger.addHandler(logging.StreamHandler())


def on_delivery_callback(error, message):
    mylogger.info(f"on_delivery_callback: {message=} was commited, error {error=}")



@lru_cache
def producer_factory(client_id: str = 'Default') -> Producer:
    return Producer(
        {  # https://github.com/confluentinc/librdkafka/blob/master/CONFIGURATION.md
            "bootstrap.servers": settings.KAFKA_URL_BOOTSTRAP_SERVERS,
            "client.id": f'CLIENT_{client_id}_Producer',
            # 'transactional.id': 'trip-producer-1', # when using transactions
        },
        logger=mylogger,
    )


def message_trip_driver(data):
    topic: str = TOPICS["trip-search"]
    trip_producer = producer_factory(client_id='Client_trip_search_producer')
    trip_producer.produce(
        topic=topic,
        key="main-event-stream".encode(),
        value=msgpack.encode(data),
        on_delivery=on_delivery_callback,
    )
    trip_producer.flush()


def message_trip_canceled(
    data
):
    topic: str = TOPICS['trip-canceled']
    trip_producer: Producer = producer_factory(client_id='Client_trip_canceled_producer')
    trip_producer.produce(
        topic,
        key=f'TripRequest#{data['id']}'.encode(),
        value=msgpack.encode(data)
    )


type KAFKA_HEADER  = tuple[str, str]
type KAFKA_HEADERS = tuple[KAFKA_HEADER, *tuple[KAFKA_HEADER, ...]]


topics_producers = defaultdict(lambda:[producer_factory()], {
    TOPICS['trip-search']: (producer_factory(client_id=TOPICS['trip-search']),),
    TOPICS['trip-canceled']: (producer_factory(client_id=TOPICS['trip-canceled']),),
})


def produce(
        topic: str, data: Any,
        key: Optional[str]=None, headers: Optional[KAFKA_HEADERS] = None):
    # assert topic in TOPICS, f'this topic {topic} is not supported, create it then add it to TOPICS'
    encoded_value: bytes = msgpack.encode(data)
    encoded_key: bytes = key.encode() if key else key
    encoded_headers: Optional[list[str, bytes]] = [
                (key, value.encode()) for key,value in headers
            ] if headers else headers
    producers: Sequence[Producer] = topics_producers[topic]
    for producer in producers:
        producer.produce(
            topic=topic,
            key=encoded_key,
            value=encoded_value,
            headers=encoded_headers
        )
        producer.flush()
