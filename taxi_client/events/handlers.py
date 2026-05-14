from abc import abstractmethod
from confluent_kafka import Message
from msgspec import msgpack
from typing import Protocol

from core.models import TripRequest, TripStatus, TripOfferStatus


class HandlerRegistry:
    handlers = []

    def __new__(cls, *args, **kwargs):
        if hasattr(cls, '_instance'): return cls._instance
        instance = super().__new__(cls, *args, **kwargs)  # object.__new__(cls)  >> [type.__new__()]
        cls._instance = instance
        return instance

    def add_handler(self, handler):
        self.handlers.append(handler)


    def topic_handler(
        self,
        topic_name: str
    ):
        for cls_hn in self.handlers:
            if cls_hn.topic == topic_name:
                return cls_hn
        return DefaultHandler


class Handler(Protocol):
    topic = None

    @staticmethod
    @abstractmethod
    def run(record_log): ...


class DefaultHandler:
    topic = "__all__"

    @staticmethod
    def run(record_log: Message):
        print(f"DefaultHandler: Ignored {record_log} ")


def handler_register(cls_hn: type[Handler]):
    singleton = HandlerRegistry()
    singleton.add_handler(cls_hn)
    return cls_hn


@handler_register
class TripDriverFoundHandler:
    topic = 'DRIVERS.TRIP.SEARCH'  # like ID to run the handler

    @staticmethod
    def run(record_log: Message):
        print(f'TripDriverFoundHandler: Received {record_log.key()}')
        value = msgpack.decode(record_log.value())
        if not value: return

        key = record_log.key().decode(encoding='utf-8').split('#')[-1]
        trip_request = TripRequest.objects.get(id=key)
        trip_request.status = TripStatus.PENDING
        for offer in value:
            trip_request.offers.create(
                driver_id=offer['id'],
                driver_vehicle_info=offer['vehicle'],
                status=TripOfferStatus.PENDING
            )
        trip_request.save()
        print('Driver Founded!')

