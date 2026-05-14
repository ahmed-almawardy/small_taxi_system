from aiokafka import AIOKafkaConsumer, AIOKafkaProducer
from aiokafka.structs import ConsumerRecord

from settings import settings
from msgspec import msgpack
import logging

logger = logging.getLogger(__name__)
logger.setLevel(logging.DEBUG)
from typing import Callable, Awaitable, Sequence


async def kafka_consumer_factory(
        group_id: str = 'trip_search_group'
):
    """
    Create and run a Kafka consumer that processes messages using a provided handler.

    This factory function initializes an AIOKafkaConsumer for a given topic and
    continuously consumes messages. Each message is passed to the supplied async
    handler function. Offsets are committed manually after successful processing.

    Args:
        handler (Callable[[ConsumerRecord, AIOKafkaProducer], Awaitable[None]]):
            Async function responsible for processing each Kafka message.

            Expected signature:
                async handler(msg: ConsumerRecord, producer: AIOKafkaProducer) -> None

            Responsibilities:
                - Perform business logic (e.g., DB operations, validation)
                - Optionally publish messages using the provided producer
                - Raise exceptions on failure (to prevent offset commit)

        producer (AIOKafkaProducer):
            A shared, already-started Kafka producer instance used to send messages.
            This should be created once at application startup and reused.

        topic (str, optional):
            Kafka topic to subscribe to. Defaults to "TRIP.SEARCH".

        group_id (str, optional):
            Consumer group ID. Determines offset tracking and load balancing
            across multiple consumers. Defaults to "client_search_group".

    Behavior:
        - Subscribes to the specified Kafka topic.
        - Consumes messages in an infinite async loop.
        - Processes messages sequentially (no built-in concurrency).
        - Commits offsets only after successful handler execution.
        - Stops the consumer gracefully on shutdown or error.

    Raises:
        Exception:
            Re-raises any exception encountered during message processing after
            stopping the consumer. This may terminate the worker if unhandled.

    Notes:
        - `enable_auto_commit` is disabled; offsets are committed manually.
        - If the handler raises an exception, the message will not be committed
          and may be reprocessed depending on Kafka settings.
        - For higher throughput, consider adding concurrency (e.g., asyncio tasks
          with a semaphore).
        - Ensure the producer lifecycle is managed externally (start/stop).
    """

    consumer = AIOKafkaConsumer(
        bootstrap_servers=settings.broker_url,
        # enable_auto_commit=True,
        # auto_commit_interval_ms=1_000,
        group_id=group_id,
        auto_offset_reset="earliest",
        key_deserializer=lambda v: bytes.decode(v) if v else v,
        value_deserializer=lambda v: msgpack.decode(v) if v else v,
    )

    await consumer.start()
    return consumer


async def start_consume(
        consumer: AIOKafkaConsumer,
        topics:  list[str] | str,
        handlers: Sequence[Callable[[ConsumerRecord, AIOKafkaProducer], Awaitable[None] ]],
        producer: AIOKafkaProducer,
):
    consumer.subscribe(topics)
    topics_index = {topic:i for i,topic in  enumerate(topics)}
    print(f'Consumer {consumer._group_id} is listening ...')
    try:
        async for msg in consumer:
            msg: ConsumerRecord
            handler_index = topics_index[msg.topic]
            handler = handlers[handler_index]
            await handler(msg, producer)
            await consumer.commit()  # inc the partition offset
    except Exception as e:
        print(f"[Consumer Error] {e=}")
        await consumer.stop()
        raise
    finally:
        await consumer.stop()
