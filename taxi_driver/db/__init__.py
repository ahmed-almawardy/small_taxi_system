from contextlib import asynccontextmanager

from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession

from settings import settings

engine = create_async_engine(settings.db_url, echo=False, plugins=["geoalchemy2"])

SessionLocal = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)


async def get_async_session():
    async with SessionLocal() as async_session:
        try:
            yield async_session
        except Exception:
            await async_session.rollback()
            raise
        finally:
            await async_session.close()


@asynccontextmanager
async def get_async_session_context():
    async with SessionLocal() as session:
        try:
            yield session
        except Exception:
            await session.rollback()
            raise