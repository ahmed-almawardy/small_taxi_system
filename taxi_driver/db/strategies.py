from typing import TypeVar, Protocol, Sequence, AsyncGenerator, Any, Generic, Optional

from geoalchemy2 import Geography
from sqlalchemy import select, Select, ScalarResult, update, Column, inspect, Result, exists
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import DeclarativeBase, selectinload, Mapper
from sqlalchemy.ext.asyncio import AsyncSession, AsyncScalarResult
from sqlalchemy.sql.operators import ge, gt, le, lt, eq, in_op
from sqlalchemy import func
from geojson_pydantic.geometries import Geometry

from db.models import Location

T = TypeVar("T", bound=DeclarativeBase)


operators_model = {"in": in_op, "eq": eq, "lt": lt, "le": le, "gt": gt, "ge": ge}


def _get_model_columns(Model: "Base", exclude=None) -> Sequence[Column]:
    return [
        col for col in Model.__table__.columns if not exclude or col.name not in exclude
    ]


def filter_to_model_cols(validated_data, model):
    mapper: Mapper[T] = inspect(model)
    mapped_keys = set(mapper.columns.keys())
    return {key: validated_data[key] for key in validated_data if key in mapped_keys}



def _parse_dbfilters(Model: "Base", **filters) -> list:
    """Parse keyword filter arguments into SQLAlchemy column filter expressions.

    Filters follow the pattern ``field__operator=value``, e.g. ``age__gt=18``.
    Unrecognised fields are silently skipped. Unrecognised operators fall back to ``eq``.

    Args:
        Model: The SQLAlchemy ORM model class whose columns are resolved against.
        **filters: Keyword arguments in the form ``field__operator=value``.

    Returns:
        A list of SQLAlchemy binary expressions ready to be passed to ``.where()``.
    """

    db_filters = []
    operator = "eq"
    for key, value in filters.items():
        field = key.split("__")
        if len(field) > 1:
            field, operator = field
        else:
            field = field[0]
        dbmodel_field = getattr(Model, field, None)
        to_dboperator = operators_model.get(operator, eq)
        db_filters.append(to_dboperator(dbmodel_field, value))
    return db_filters


class RepoStrategy(Protocol[T]):
    """Structural protocol describing the interface every repo strategy must satisfy.

    Concrete strategy classes (e.g. ``RepoBasicStrategy``) implement this protocol.
    Consumers can type-hint against ``RepoStrategy`` to remain decoupled from
    any specific implementation.
    """

    def __init__(self, model: type[T], dbsession: AsyncSession) -> None: ...

    async def _validate_passed_filters(self, old_query, filters) -> Select: ...
    async def get_create(self, validated_data: dict) -> tuple[T, bool]: ...
    async def bulk_create(
        self, validated_data: list[dict[str, Any]]
    ) -> Sequence[T]: ...
    async def get(self, **lookup_fields) -> T | None: ...
    async def add(self, item) -> T: ...
    async def update(self, id, item) -> T: ...
    async def bulk_update(self, items: list[dict]) -> Sequence[T]: ...
    async def bulk_update_create(self, items: list[dict]) -> Sequence[T]: ...
    async def bulk_instance_create_update(self, instances: Sequence[T]) -> Sequence[T] : ...
    async def delete(self, instance: T): ...
    async def get_all(self, limit=100, offset=0, eager_load=None, **filters): ...
    async def get_all_gen(
        self, limit=100, offset=0, batch=100, **filters
    ) -> AsyncGenerator: ...
    async def add_to_session_commit(self, instance: T) -> T: ...
    async def count(self, **filters) -> int: ...
    async def exists(self, **filters) -> bool: ...


class BaseGeoStrategy(RepoStrategy[T], Protocol[T]):
    async def geo_filter_by(self, coords: Geometry): ...
    async def geo_find_nearest(self, coords: Geometry): ...
    async def geo_covers(
        self,
    ): ...
    async def geo_dynamic_func(self, ST_func: func, compare_against) -> Sequence[T]: ...
    async def geo_contains(self, geometry_aganist: Geometry): ...
    async def geo_bbox_intersects(self, bbox: Sequence[float],
                                  limit: int = 1,
                                  eager: Optional[list[str]]=None) -> Result[tuple[T, int]]: ...
    async def filter_wkt_area_distance(self, wkt: str, radius: int = 5000, eager_load=None): ...

    async def add_driver_location(self, values: dict) : ...


class RepoBasicStrategy(Generic[T]):
    """Concrete strategy for simple CRUD operations with lightweight filter parsing.

    Designed for single-table access patterns. For more advanced needs (joins,
    subqueries, CTEs), create a separate strategy class and swap it in via
    ``Repo.strategy``.
    """

    def __init__(self, model: type[T], dbsession: AsyncSession):
        """
        Args:
            model: The SQLAlchemy ORM model class this strategy operates on.
            dbsession: An active async SQLAlchemy session.
        """

        self.model = model
        self.dbsession = dbsession

    async def _validate_passed_filters(self, old_query, filters) -> Select:
        if filters:
            db_filters = _parse_dbfilters(self.model, **filters)
            return old_query.where(*db_filters)
        return old_query

    async def add_to_session_commit(self, instance: T) -> T:
        self.dbsession.add(instance)
        await self.dbsession.commit()
        await self.dbsession.refresh(instance)
        return instance

    async def count(self, **filters) -> int:
        stmt = func.count(self.model.id)
        if filters:
            subquery = select(self.model).filter_by(**filters).subquery()
            stmt = select(func.count()).select_from(subquery)
        return await self.dbsession.scalar(stmt)

    async def get_create(self, validated_data: dict):
        validated_data = filter_to_model_cols(validated_data, self.model)

        model = await self.get(**validated_data)
        if model:
            return model, False
        new_model = await self.add(validated_data)
        return new_model, True

    async def get(self, eager=None, **lookup_fields) -> T | None:
        lookup_fields   = filter_to_model_cols(lookup_fields, self.model)
        modeldb_filters = _parse_dbfilters(self.model, **lookup_fields)
        if not modeldb_filters: return
        qs = select(self.model).where(*modeldb_filters)
        if eager:
            for relation_str in eager:
                qs = qs.options(selectinload(getattr(self.model, relation_str)))

        return await self.dbsession.scalar(qs)

    async def create(self, item_dict):
        return await self.add(item_dict)

    async def add(self, item_dict):
        model_instance =  self.model(**item_dict)
        self.dbsession.add(model_instance)
        await self.dbsession.commit()
        await self.dbsession.refresh(model_instance)
        return model_instance

    async def update(self, item):
        qs = (
            update(self.model)
            .where(self.model.id == item["id"])
            .values(**item)
            .returning(self.model)
        )
        await self.dbsession.commit()
        return await self.dbsession.scalar(qs)

    async def delete(self, id):
        db_record = await self.get(id=id)
        return await self.dbsession.delete(db_record)

    async def get_all(self, limit=10, offset=0, eager_load=None, **filters):
        query = (
            select(self.model)
            .limit(limit)
            .offset(offset)
            .order_by(self.model.id.desc())
        )
        if eager_load:
            query = query.options(*eager_load)

        validated_query = await self._validate_passed_filters(query, filters)
        scalars: ScalarResult[T] = await self.dbsession.scalars(validated_query)
        return scalars.unique().all()

    async def get_all_gen(self, limit=100, offset=0, batch=100, **filters):
        qs = (
            select(self.model)
            .limit(limit)
            .offset(offset)
            .execution_options(yield_per=batch)
        )
        qs_filters = await self._validate_passed_filters(qs, filters)
        stream: AsyncScalarResult[T] = await self.dbsession.stream_scalars(qs_filters)
        async for chunck in stream.partitions(batch):
            yield chunck

    async def bulk_update(self, items: list[dict]) -> Sequence[T]:
        await self.dbsession.execute(update(self.model), items)
        await self.dbsession.commit()
        return await self.get_all(
            limit=len(items), offset=0, id__in=[item["id"] for item in items]
        )

    async def bulk_instance_create_update(self, instances: Sequence[T]) -> Sequence[T]:
        self.dbsession.add_all(instances)
        await self.dbsession.commit()
        await self.dbsession.flush()
        return instances

    async def bulk_update_create(self, items: list[dict]) -> Sequence[T]:
        if not items:
            raise ValueError("bulk_update_create requires at least one item")
        qs = (
            insert(self.model)
            .values(items)
            .on_conflict_do_update(
                index_elements=[self.model.id],
                set_={
                    col.name: insert(self.model).excluded[col.name]
                    for col in _get_model_columns(self.model, {"id"})
                },
            )
            .returning(self.model)
        )
        res = await self.dbsession.scalars(qs)
        await self.dbsession.commit()
        return res.all()

    async def bulk_create(self, items: list[dict]) -> Sequence[T]:
        if not items:
            raise ValueError("bulk_create requires at least one item")
        qs = insert(self.model).values(items).returning(self.model)
        res = await self.dbsession.scalars(qs)
        await self.dbsession.commit()
        return res.all()

    async def refresh(self, instance, only_fields=None):
        await self.dbsession.refresh(instance, attribute_names=only_fields)
        return instance

    async def exists(self, **filters) -> bool:
        stmt = await self._validate_passed_filters(exists(), filters)
        return  await self.dbsession.scalar(select(stmt))



class RepoGeoStrategy(RepoBasicStrategy[T]):
    async def geo_bbox_intersects(
            self,
            bbox: list[float],
            limit: int=1,
            eager: Optional[list[str]] = None
    ) -> Result[tuple[T, int]]:
        env = func.ST_MakeEnvelope(*bbox, 4326)
        distance_meters  = func.ST_Distance(
            func.cast(self.model.geometry, Geography),
            func.cast(env, Geography),
        ).label('meters')

        stmt = select(self.model, distance_meters).where(
            func.ST_Intersects(
                func.cast(self.model.geometry, Geography), # to meters
                func.cast(env, Geography), # to meters
            )
        ).order_by(distance_meters).limit(limit)
        if eager: # should be there forevery method
            for related_name_str in eager:
                related_name = getattr(self.model, related_name_str)
                print(f'{related_name}')
                stmt = stmt.options(selectinload(related_name))

        return await self.dbsession.execute(stmt)

    async def filter_wkt_area_distance(
            self, wkt: str, radius: int = 5000, eager_load=None) -> Result[tuple[T, float]]:
        # wkt_ewkt = func.ST_Transform(
        #     func.ST_GeogFromText(wkt, 4326),
        # )
        wkt_ewkt = f"SRID=4326;{wkt}"  # ensure SRID
        geo_ewkt = func.ST_GeogFromText(wkt_ewkt)
        geo_geometry = func.cast(self.model.geometry, Geography)
        # func.ST_Transform( # 4326 uses WGS 84 as a foundation for degrees
        #     func.ST_GeoFromText(wkt, 4326), 32636 # 32636
        # )
        distance_exp = func.ST_Distance(
                geo_ewkt,
                geo_geometry,
                True
            ).label('distance_meters')

        stmt = select(self.model, distance_exp).where(
            func.ST_DWithin(geo_ewkt, geo_geometry, radius)
        ).order_by(distance_exp)
        if eager_load:
            stmt = stmt.options(*eager_load)
        return await self.dbsession.execute(stmt)


    async def geo_filter_by(self, coords: Geometry): ...
    async def geo_find_nearest(self, coords: Geometry): ...
    async def geo_covers(
        self,
    ): ...
    async def geo_contains(self, geometry_aganist: Geometry):
        qs = select(self.model).where(self.model.geometry.contains(geometry_aganist))
        scalars = await self.dbsession.scalars(qs)
        return scalars.all()

    async def geo_dynamic_func(
        self, ST_func: func, compare_against: Geometry, limit=50, offset=0
    ) -> Sequence[T]:
        distance = func.ST_Distance(self.model.geometry, compare_against).label(
            "distance"
        )
        qs = (
            select(self.model, distance)
            .where(ST_func(self.model.geometry, compare_against))
            .order_by(distance)
            .limit(limit)
            .offset(offset)
        )
        scalars = await self.dbsession.scalars(qs)
        return scalars.all()

    async def geo_get(self, id):
        return await self.dbsession.execute(
            select(
                self.model, func.ST_AsGeoJSON(self.model.geometry).label("as_geojson")
            ).where(self.model.id == id)
        )

    async def refresh(self, instance, only_fields=None):
        await self.dbsession.refresh(instance, attribute_names=only_fields)
        return instance

    async def add_driver_location(self, values: dict) :
        insert(Location).values(values).on_conflict_do_update(index_elements=['id'], set_={})

