"""Database configuration and models for PostgreSQL persistence."""
import os
import uuid
from datetime import datetime
from sqlalchemy import Column, String, Integer, Boolean, DateTime, Text, JSON, ForeignKey, Index, text as sa_text
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from sqlalchemy.orm import DeclarativeBase, relationship
from config import DATABASE_URL


class Base(DeclarativeBase):
    pass


class User(Base):
    """User account for authentication."""
    __tablename__ = "users"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    email = Column(String(255), unique=True, nullable=False, index=True)
    username = Column(String(100), unique=True, nullable=False, index=True)
    hashed_password = Column(String(255), nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    last_login = Column(DateTime, nullable=True)


class Analysis(Base):
    """Represents a completed analysis job (history entry)."""
    __tablename__ = "analyses"

    id = Column(String, primary_key=True)
    name = Column(String, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    total_keywords = Column(Integer, default=0)
    settings = Column(JSON, default=dict)
    results = Column(JSON, default=list)
    pillar_classifications = Column(JSON, default=list)
    macro_pillar_data = Column(JSON, default=list)
    logs = Column(JSON, default=list)

    serp_entries = relationship("SerpCache", back_populates="analysis", cascade="all, delete-orphan")


class SerpCache(Base):
    """Stores SERP raw data per keyword per analysis."""
    __tablename__ = "serp_cache"

    id = Column(Integer, primary_key=True, autoincrement=True)
    analysis_id = Column(String, ForeignKey("analyses.id", ondelete="CASCADE"), nullable=False)
    keyword = Column(String, nullable=False)
    serp_data = Column(JSON, default=dict)

    analysis = relationship("Analysis", back_populates="serp_entries")

    __table_args__ = (
        Index("ix_serp_analysis_keyword", "analysis_id", "keyword", unique=True),
    )


# Async engine and session factory
engine = create_async_engine(DATABASE_URL, echo=False, pool_size=10, max_overflow=20)
async_session = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


async def init_db():
    """Create all tables if they don't exist, and apply schema migrations."""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        # Add 'logs' column if missing (for existing DBs)
        await conn.execute(
            sa_text("ALTER TABLE analyses ADD COLUMN IF NOT EXISTS logs JSONB DEFAULT '[]'")
        )


async def close_db():
    """Dispose of the engine connection pool."""
    await engine.dispose()
