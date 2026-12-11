from dotenv import load_dotenv
import os
import psycopg.errors
from typing import Annotated
from contextlib import asynccontextmanager
from psycopg_pool import AsyncConnectionPool
from fastapi import FastAPI, Request, HTTPException, Response, Depends, Cookie
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.responses import RedirectResponse
from database.schemas import UsernameStr, SignUp, SignIn, NotAuthenticated
from database.signup import get_user, generate_user
from database.signin import signin_user, verify_jwt, ACCESS_AGE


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
templates = Jinja2Templates(directory="templates")





# Customer Error Handler
@app.exception_handler(NotAuthenticated)
async def not_authenticated_handler(request: Request, exc: NotAuthenticated):
    return RedirectResponse(url="/", status_code=303)


# Create Account
@app.get("/users/signup")
def check_user_exists(conn, identifier: UsernameStr | EmailStr) -> None:
    return get_user(conn, identifier)

@app.post("/users/signup", status_code=201)
def create_user(conn, user_info: SignUp) -> bool:
    try:
        return generate_user(conn, user_info)
    except psycopg.errors.UniqueViolation:
        raise HTTPException(status_code=409, detail="Username or email already exists.")


# Login to Account
@app.post("/users/signin", status_code=200)
def login_user(conn, user_info: SignIn, response: Response):
    try:
        access_token: str = signin_user(conn, user_info)
    except ValueError:
        raise HTTPException(status_code=401, detail="Invalid credentials, please try again.")

    response.set_cookie(
        key="access_token",
        value=access_token,
        max_age=ACCESS_AGE * 60,
        httponly=True,
        samesite="lax",
        path="/",
    )
    return {"message": "Logged in", "status_code": 200}

@app.post("/users/signout", status_code=204)
def logout_user(response: Response):
    response.delete_cookie("access_token", path="/", httponly=True, samesite="lax")


# Navigation Endpoints
@app.get("/")
def index(request: Request, access_token: Annotated[str | None, Cookie()] = None):
    if access_token and verify_jwt(access_token) is not None:
        return RedirectResponse(url="/users/profile", status_code=307)
    return templates.TemplateResponse(request=request, name="index.html")

def get_current_user(access_token: Annotated[str | None, Cookie()] = None) -> dict | None:
    if access_token is None:
        raise NotAuthenticated()
    payload: dict | None = verify_jwt(access_token)
    if payload is None:
        raise NotAuthenticated()
    return payload

@app.get("/users/profile", status_code=200)
def profile(request: Request, user: Annotated[dict, Depends(get_current_user)]):
    return templates.TemplateResponse(request=request, name="profile.html", context={"user": user})
