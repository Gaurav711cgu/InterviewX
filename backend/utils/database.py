"""InterviewX — Database & Redis utilities"""
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker, DeclarativeBase
import redis.asyncio as aioredis
from utils.config import settings

engine = create_async_engine(settings.DATABASE_URL.replace("postgresql://", "postgresql+asyncpg://"), echo=False)
AsyncSessionLocal = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

class Base(DeclarativeBase):
    pass

_redis_client = None

async def init_db():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

async def init_redis():
    global _redis_client
    _redis_client = await aioredis.from_url(settings.REDIS_URL, decode_responses=True)

async def get_redis():
    return _redis_client

async def get_db():
    async with AsyncSessionLocal() as session:
        yield session
