import os
from typing import Annotated
from dotenv import load_dotenv
from fastapi import Depends, Request
from psycopg import AsyncConnection
from psycopg_pool import AsyncConnectionPool


load_dotenv()
DB_URL = os.getenv("DB_URL")


def create_pool() -> AsyncConnectionPool:
    return AsyncConnectionPool(
        DB_URL,
        kwargs={"autocommit": True},
        open=False
    )

async def get_conn(request: Request):
    async with request.app.state.pool.connection() as conn:
        yield conn


DbConn = Annotated[AsyncConnection, Depends(get_conn)]