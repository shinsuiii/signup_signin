from dotenv import load_dotenv
import os

from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from psycopg_pool import AsyncConnectionPool
from fastapi.staticfiles import StaticFiles
from fastapi.responses import RedirectResponse

from database.pool import create_pool
from routers import auth, pages
from schemas import NotAuthenticated


load_dotenv()
DB_URL: str = os.getenv("DB_URL")

@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.pool = AsyncConnectionPool(
        DB_URL,
        kwargs={"autocommit": True},
        open=False,
    )
    await app.state.pool.open()
    yield
    await app.state.pool.close()


app = FastAPI(lifespan=lifespan)
app.mount("/static", StaticFiles(directory="static"), name="static")
app.include_router(auth.router)
app.include_router(pages.router)


@app.exception_handler(NotAuthenticated)
async def not_authenticated_handler(request: Request, exc: NotAuthenticated):
    return RedirectResponse(url="/", status_code=303)
