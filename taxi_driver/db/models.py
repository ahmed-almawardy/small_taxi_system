from __future__ import annotations

import enum
from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    Integer,
    String,
    ForeignKey,
    DateTime,
    Boolean,
    Float,
    text,
    Enum as SQLEnum,
    Numeric, BigInteger,
)
from sqlalchemy.orm import declarative_base, relationship, backref
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.dialects.postgresql import ARRAY

# from sqlalchemy.dialects.postgresql import TIMESTAMP
from geoalchemy2 import Geography
# from geoalchemy2 import Geometry
# from shapely.geometry.point import Point


Base = declarative_base()


class DriverNotification(Base):
    """notification appears to driver profile"""

    __tablename__ = "drivers_notifications"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    is_read: Mapped[bool] = mapped_column(Boolean, default=False)
    sent_at: Mapped[datetime] = mapped_column(
        DateTime(
            timezone=True,
        )
    )
    body: Mapped[str] = mapped_column(String(250))
    title: Mapped[str] = mapped_column(String(100))

    driver_id: Mapped[int] = mapped_column(
        ForeignKey(column="drivers.id", ondelete="CASCADE", name="fk_driver_id"),
    )
    driver: Mapped["Driver"] = relationship(
        "Driver",
        lazy="selectin",
        back_populates="notifications",
        passive_deletes=True,  # works with  ondelete='CASCADE'
    )


class Location(Base):
    __tablename__ = "locations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    geometry: Mapped[Geography] = mapped_column(Geography("POINT"))
    external_id: Mapped[int] = mapped_column(
        Integer,
        nullable=True,
    )
    osm_id: Mapped[int] = mapped_column(BigInteger)
    place_id: Mapped[int] = mapped_column(BigInteger)
    name: Mapped[str] = mapped_column(String(200))
    osm_type: Mapped[str] = mapped_column(String(200))
    category: Mapped[str] = mapped_column(String(200), nullable=True)
    addresstype: Mapped[str] = mapped_column(String(200), nullable=True)
    area_id: Mapped[int] = mapped_column(ForeignKey('drivers_areas.id', ondelete='CASCADE'), )

    area: Mapped[Area] = relationship(
        "Area",
        back_populates='locations',
        uselist=False,
        cascade='merge, delete',
        passive_deletes=False,
        passive_updates=False,
    )
    drivers: Mapped[list[Driver]] = relationship(
        'Driver',
        back_populates='location',
    )



class TripOffer(Base): # do we need to make an offer.
    __tablename__ = "trips_offers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    location_from_id: Mapped[int] = mapped_column(Integer, nullable=False)
    location_to_id: Mapped[int] = mapped_column(Integer, nullable=False)
    area_id: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=text("NOW()"))
    expires_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=text("NOW() + INTERVAL '15 MINUTES'")
    )
    driver_id: Mapped[int] = mapped_column(ForeignKey('drivers.id', ondelete='CASCADE'), nullable=False)


class TripStatus(enum.StrEnum):
    PENDING = "pending"
    DRIVER_GOING_TO_CLIENT = "driver_going_to_client"
    DRIVER_WAITING_CLIENT = "driver_waiting_client"
    STARTED = "started"
    DRIVING = "driving"
    STOPPED = "stopped"
    DRIVER_CANCELED = "driver_canceled"
    CLIENT_CANCELED = "client_canceled"
    TECH_ISSUE = "tech_issue"
    ACCIDENT = "accident"
    ERROR = "error"
    FINISHED = "finished"


class Trip(Base):
    __tablename__ = "trips"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    trip_offer_id: Mapped[int] = mapped_column(
        ForeignKey("trips_offers.id"), nullable=False
    )
    driver_id: Mapped[int] = mapped_column(ForeignKey("drivers.id"), nullable=False)
    client_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    status: Mapped[str] = mapped_column(SQLEnum(TripStatus), default=TripStatus.PENDING)
    price: Mapped[Decimal] = mapped_column(
        Numeric(precision=8, asdecimal=True, scale=2)
    )
    currency: Mapped[str] = mapped_column(String(50))
    pre_calc_route: Mapped[Geography] = mapped_column(
        Geography("LineString", nullable=False)
    )
    started_at: Mapped[datetime] = mapped_column(DateTime, nullable=True)
    picked_up_at: Mapped[datetime] = mapped_column(DateTime, nullable=True)
    dropped_at: Mapped[datetime] = mapped_column(DateTime, nullable=True)
    finished_at: Mapped[datetime] = mapped_column(DateTime, nullable=True)


class Area(Base):
    __tablename__ = "drivers_areas"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(250), nullable=False)
    bbox: Mapped[list[float]] = mapped_column(ARRAY(Float), nullable=True)
    geometry: Mapped[Geography] = mapped_column(Geography("POLYGON"), nullable=True)
    osm_id: Mapped[int] = mapped_column(BigInteger, index=True)
    osm_type: Mapped[str] = mapped_column(String(10), nullable=True)
    osm_key: Mapped[str] = mapped_column(String(50), nullable=True)
    osm_value: Mapped[str] = mapped_column(String(50), nullable=True)

    # do we really need it ?
    # covered_locations: Mapped[list[Location]] = relationship(
    #     "Location",
    #     primaryjoin="func.ST_Covers(foreign(Area.geometry), Location.geometry).as_comparison(1,2)",
    #     backref=backref("covering_area", uselist=False),
    #     viewonly=True,
    #     uselist=True,
    # )

    locations: Mapped[list[Location]] = relationship(
        'Location',
        back_populates='area',
        cascade='delete',
        passive_updates=False,
        passive_deletes=False,
        post_update=False,
        uselist=True,
    )

    drivers: Mapped[list['Driver']] = relationship(
        'Driver',
        back_populates='areaofwork',
    )


class Tiers(enum.StrEnum):
    VIP = 'VIP'
    normal = 'normal'
    comfort = 'comfort'


class Driver(Base):
    __tablename__ = "drivers"

    id: Mapped[str] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(250), nullable=False)
    location_id: Mapped[int] = mapped_column(ForeignKey('locations.id', ondelete='SET NULL', name='fk_driver_location_id'), nullable=True, index=True) # location in which he waits for a new order
    location: Mapped[Location] = relationship(
        'Location',
        back_populates='drivers',
    )
    is_blocked: Mapped[bool] = mapped_column(Boolean, default=False)
    is_busy: Mapped[bool] = mapped_column(Boolean, default=False)
    phone: Mapped[str] = mapped_column(String(30), index=True)

    notifications: Mapped[list[DriverNotification]] = relationship(
        "DriverNotification",
        # lazy="selectin",
        back_populates="driver",
        cascade="all, delete-orphan",
    )
    area_id: Mapped[int] = mapped_column(
        ForeignKey("drivers_areas.id", ondelete="CASCADE", name="fk_driver_area_id"),
        nullable=True,
        index=True,
    )
    areaofwork: Mapped[Area] = relationship(
        "Area",
        back_populates="drivers",
    ) # no need to delete!?

    vehicle: Mapped[Vehicle] = relationship(
        'Vehicle',
        back_populates='driver'
    )



class Vehicle(Base):
    __tablename__ = 'drivers_vehicles'

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    model: Mapped[str] = mapped_column(String(100))
    number: Mapped[str] = mapped_column(String(40))
    color: Mapped[str] = mapped_column(String(30))
    tier: Mapped[str] = mapped_column(SQLEnum(Tiers, ), default=Tiers.normal)
    driver_id: Mapped[int] = mapped_column(ForeignKey('drivers.id', ondelete='CASCADE', name='fk_vehicle_driver_id'))
    driver: Mapped[Driver] = relationship(
        'Driver',
        back_populates='vehicle',
    )