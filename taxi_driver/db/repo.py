from typing import TypeVar, Generic, Protocol

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from db import get_async_session
from db.models import Driver, DriverNotification, Area, TripOffer, Location, Vehicle
from sqlalchemy.orm import DeclarativeBase

from db.strategies import RepoBasicStrategy, RepoGeoStrategy, RepoStrategy, BaseGeoStrategy


T = TypeVar("T", bound=DeclarativeBase)


class Repo(Generic[T]):
    def __init__(
        self,
        dbsession: AsyncSession,
        model: type[T],
        strategy_cls: type[RepoStrategy[T]] = RepoBasicStrategy,
    ):
        self.__dbsession = dbsession
        self.model = model
        self.strategy = strategy_cls(model, dbsession)

    def __call__(self, *args, **kwargs):
        strategy = kwargs.pop("strategy", RepoBasicStrategy)
        model = kwargs.pop("model", self.model)
        self.strategy = strategy(model, self.__dbsession)
        return self.strategy

    def __enter__(self) -> RepoStrategy[T]:
        return self.strategy

    def __exit__(self, exc_type, exc_val, exc_tb):
        if exc_type:
            print(f"{self} {exc_type} {exc_val} {exc_tb}")
        return

    def __str__(self):
        return f"Repo{self.model.__tablename__.upper()}"




type DriverRepo = RepoStrategy[Driver]
type VehicleRepo = RepoStrategy[Vehicle]
type NotificationRepo = RepoStrategy[DriverNotification]
type AreaRepo = BaseGeoStrategy[Area]
type LocationRepo = BaseGeoStrategy[Location]
type TripOfferRepo = RepoStrategy[TripOffer]


def get_driver_repo(dbsession: AsyncSession = Depends(get_async_session)) -> DriverRepo:
    """Dependency for getting driver repo instance."""
    with Repo(dbsession=dbsession, model=Driver) as strategy:
        return strategy


def get_notification_repo(
    dbsession: AsyncSession = Depends(get_async_session),
) -> NotificationRepo:
    """Dependency for getting notification repo instance."""
    with Repo(dbsession=dbsession, model=DriverNotification) as strategy:
        return strategy


def get_area_repo(
    dbsession: AsyncSession = Depends(get_async_session),
) -> AreaRepo:
    """Dependency for getting Area repo instance."""
    model = Area
    with Repo(
        dbsession=dbsession, model=model, strategy_cls=RepoGeoStrategy[model]
    ) as strategy:
        return strategy


def get_trip_offer_repo(
    dbsession: AsyncSession = Depends(get_async_session),
) -> TripOfferRepo:
    """Dependency for getting Area repo instance."""
    model = TripOffer
    with Repo(dbsession=dbsession, model=model) as strategy:
        return strategy



def get_location_repo(
    dbsession: AsyncSession = Depends(get_async_session),
) -> LocationRepo:
    """Dependency for getting Area repo instance."""
    model = Location
    with Repo(
        dbsession=dbsession, model=model, strategy_cls=RepoGeoStrategy[model]
    ) as strategy:
        return strategy


class RepoRegistryProtocol(Protocol):
    def get_driver_repo(self) -> DriverRepo: ...
    def get_notification_repo(self) -> NotificationRepo: ...
    def get_area_repo(self) -> AreaRepo: ...
    def get_trip_offer_repo(self) -> TripOfferRepo: ...
    def get_location_repo(self) -> LocationRepo: ...
    def get_vehicle_repo(self) -> VehicleRepo: ...



class RepoRegistry:
    """
    Providing a neet facade to interact with repo strategics
    """
    def __init__(self, dbsession: AsyncSession = Depends(get_async_session)):
        self.dbsession = dbsession

    def get_driver_repo(self) -> DriverRepo:
        """Dependency for getting driver repo instance."""
        with Repo(dbsession=self.dbsession, model=Driver) as strategy:
            return strategy

    def get_vehicle_repo(self):
        """Dependency for getting vehicle repo instance."""
        with Repo(dbsession=self.dbsession, model=Vehicle) as strategy:
            return strategy


    def get_notification_repo(self) -> NotificationRepo:
        """Dependency for getting notification repo instance."""
        with Repo(dbsession=self.dbsession, model=DriverNotification) as strategy:
            return strategy

    def get_area_repo(self) -> AreaRepo:
        """Dependency for getting Area repo instance."""
        model = Area
        with Repo(dbsession=self.dbsession, model=model, strategy_cls=RepoGeoStrategy[model]) as strategy:
            return strategy

    def get_trip_offer_repo(self) -> TripOfferRepo:
        """Dependency for getting Area repo instance."""
        model = TripOffer
        with Repo(dbsession=self.dbsession, model=model) as strategy:
            return strategy

    def get_location_repo(self) -> LocationRepo:
        """Dependency for getting Area repo instance."""
        model = Location
        with Repo(
                dbsession=self.dbsession, model=model, strategy_cls=RepoGeoStrategy[model]
        ) as strategy:
            return strategy

