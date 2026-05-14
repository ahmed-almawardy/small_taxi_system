from aiokafka import AIOKafkaProducer
from aiokafka.errors import KafkaConnectionError
from msgspec import msgpack
from tenacity import (retry, stop_after_attempt, stop_after_delay, wait_random, retry_if_exception_type)
from settings import settings


@retry(
    reraise=True,
    stop=( stop_after_attempt( 10 ) | stop_after_delay( 10 * 60 ) ),
    wait= wait_random( 1, 5 ),
    retry=retry_if_exception_type( KafkaConnectionError )

)
async def kafka_producer_factory(
    client_id: str = 'Default-aioKafka-Producer'
) -> AIOKafkaProducer:
    producer: AIOKafkaProducer = AIOKafkaProducer(
        bootstrap_servers=settings.broker_url,
        client_id=client_id,
        key_serializer= str.encode,
        value_serializer=msgpack.encode,
    )
    try:
        await producer.start()
        print(f'Producer is Up {producer.client=}')
    except Exception:
        await producer.stop()
        raise

    return producer
