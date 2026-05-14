from confluent_kafka import Consumer
from confluent_kafka import Message
from msgspec import msgpack
import logging

from django.conf import settings
from events.handlers import HandlerRegistry

mylogger = logging.getLogger()
mylogger.addHandler(logging.FileHandler(filename=settings.BASE_DIR / 'events' /'consumers.log'))


def consumer_factory(
    group_id: str= 'Client_Trip_SEARCH'
) -> Consumer:
    from django.conf import settings
    return Consumer(
        {
            "bootstrap.servers": settings.KAFKA_URL_BOOTSTRAP_SERVERS,
            # "bootstrap.servers": "kafka_cn:9092",
            "group.id": group_id,

        }
    )


def start_consumer(
    consumer: Consumer,
    topics: list[str] = None
) -> None:
    consumer.subscribe(topics=topics)

    while True:
        msg: Message = consumer.poll(timeout=1.0)  # 1 second wait
        if msg is None:
            continue
        if msg.error():
            print(msg.error())
            mylogger.error(msg.error())
            continue
        try:
            # process msg
            HandlerRegistry(

            ).topic_handler(
                topic_name=msg.topic()
            ).run(msg)
        except Exception as e:
            print(f'[MSG-TOPIC]{msg.topic()} [MSG-OFFSET]{msg.offset()}  Error: {e=}')
            mylogger.error(f'[MSG-TOPIC]{msg.topic()} [MSG-OFFSET]{msg.offset()}  Error: {e=}')


