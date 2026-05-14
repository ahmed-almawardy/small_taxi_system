from functools import lru_cache

from pydantic_settings import SettingsConfigDict, BaseSettings


class AppSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env")
    # app
    app_port: int
    app_listen: str
    app_debug: bool
    app_secret: str
    app_workers_count: int
    app_reload: bool

    # db
    db_user: str
    db_name: str
    db_password: str
    db_host: str
    db_port: str

    # logging
    sentry_dsn: str
    # brokers
    kafka_host: str
    kafka_port: int
    # phonenumbers
    allowed_phone_regions: set[str] = {"EG", "US", "RU"}

    # nominatim
    nominatim_url: str

    @property
    def db_url(self) -> str:
        return f"postgresql+asyncpg://{self.db_user}:{self.db_password}@{self.db_host}:{self.db_port}/{self.db_name}"

    @property
    def broker_url(self) -> str:
        return f"{self.kafka_host}:{self.kafka_port}"


@lru_cache
def get_settings():
    return AppSettings()


settings = get_settings()


class TestSettings(AppSettings):
    model_config = SettingsConfigDict(env_file=".env.test")

    @property
    def db_url(self) -> str:
        # return f'postgresql+asyncpg://{self.db_user}:{self.db_password}@localhost:{self.db_port}/{self.db_name}'
        return f"postgresql+asyncpg://{self.db_user}:{self.db_password}@localhost:{self.db_port}/postgres"


test_settings = TestSettings()
