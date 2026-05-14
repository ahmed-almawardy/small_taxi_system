from taxi_client.settings import *

DATABASES["default"]["HOST"] = "localhost"
CACHES = {
    "default": {
        "BACKEND": "django_redis.cache.RedisCache",
        "LOCATION": "redis://localhost:6379/0",
        "OPTIONS": {
            "CLIENT_CLASS": "django_redis.client.DefaultClient",
            # "PASSWORD": os.environ.get('REDIS_PASS', 12345),
        },
    }
}


KAFKA_URL_BOOTSTRAP_SERVERS = "localhost:9092"
NOMINATIM_URL = 'http://localhost:8080/'
