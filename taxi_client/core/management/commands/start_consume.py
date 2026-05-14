import signal
from confluent_kafka import Consumer
from  django.core.management import BaseCommand

from events.consumers import consumer_factory, start_consumer


class Command(BaseCommand):

    def add_arguments(self, parser):
        parser.add_argument(
            "topics", help="topics to consumer. (seperated with comma ',' )",
        )

    def handle(self, *args, **options):
        topics: str = options.pop('topics') # throws errors safety first
        topics_list: list[str] = topics.split(',')

        self.stdout.write(f'Consuming topics {topics_list}')
        consumer = consumer_factory()
        self.__handle_CRTL_C(consumer)
        start_consumer(consumer=consumer, topics=topics_list)


    def __handle_CRTL_C(self, consumer: Consumer):
        def __handle(sig, frame):
            print('\nForce program existing.. ')
            consumer.unsubscribe()
            consumer.close()
            exit(0)
         # pressing on CRTL + C on keyboard
        signal.signal(signal.SIGINT, __handle) # adding listener for os events