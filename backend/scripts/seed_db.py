"""
Seed the database with an admin user and sample data.

Usage:
    cd backend
    python scripts/seed_db.py
"""
from __future__ import annotations

import asyncio
import sys
import os

# ensure the backend package is on sys.path
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from sqlalchemy.ext.asyncio import AsyncSession
from core.database import async_session_factory, engine
from models.orm import Base, User, Dataset
from auth.security import get_password_hash


SEED_USERS = [
    {
        "email": "admin@idp.local",
        "full_name": "IDP Admin",
        "hashed_password": get_password_hash("Admin1234!"),
        "role": "admin",
        "is_active": True,
    },
    {
        "email": "analyst@idp.local",
        "full_name": "Data Analyst",
        "hashed_password": get_password_hash("Analyst1234!"),
        "role": "analyst",
        "is_active": True,
    },
    {
        "email": "viewer@idp.local",
        "full_name": "Report Viewer",
        "hashed_password": get_password_hash("Viewer1234!"),
        "role": "viewer",
        "is_active": True,
    },
]


async def seed() -> None:
    # Create all tables
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with async_session_factory() as session:
        session: AsyncSession

        # Users
        for u in SEED_USERS:
            existing = await session.get(User, u["email"])
            if existing is None:
                session.add(User(**u))
                print(f"  [+] User  {u['email']}")
            else:
                print(f"  [=] User  {u['email']} (already exists)")

        await session.commit()

    print("\nSeed complete.")


if __name__ == "__main__":
    asyncio.run(seed())
