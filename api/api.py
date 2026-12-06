import psycopg.errors
from typing import Annotated
from pydantic import BaseModel, EmailStr, ConfigDict, Field
from fastapi import FastAPI, Request, HTTPException, Response, Depends, Cookie
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.responses import RedirectResponse
from database.signup import get_user, generate_user
from database.signin import signin_user, verify_jwt, ACCESS_TOKEN_AGE


app = FastAPI()
app.mount("/static", StaticFiles(directory="static"), name="static")
templates = Jinja2Templates(directory="templates")

UsernameStr = Annotated[str, Field(pattern=r"^[a-zA-Z][a-zA-Z0-9_]{2,29}$")]
PasswordStr = Annotated[str, Field(pattern=r"^(?=.*[a-z])(?=.*[A-Z])(?=.*\d)[^\s]{8,64}$")]


class SignUp(BaseModel):
    model_config = ConfigDict(regex_engine="python-re")
    username: UsernameStr
    email: EmailStr
    password: PasswordStr

class SignIn(BaseModel):
    model_config = ConfigDict(regex_engine="python-re")
    identifier: UsernameStr | EmailStr
    password: PasswordStr

class NotAuthenticated(Exception):
    pass


@app.exception_handler(NotAuthenticated)
async def not_authenticated_handler(request: Request, exc: NotAuthenticated):
    return RedirectResponse(url="/", status_code=303)


@app.get("/")
def index(request: Request, access_token: Annotated[str | None, Cookie()] = None):
    if access_token and verify_jwt(access_token) is not None:
        return RedirectResponse(url="/users/profile", status_code=307)
    return templates.TemplateResponse(request=request, name="index.html")


@app.get("/users/signup")
def check_user_exists(identifier: UsernameStr | EmailStr):
    return get_user(identifier)

@app.post("/users/signup", status_code=201)
def create_user(user_info: SignUp):
    try:
        return generate_user(user_info)
    except psycopg.errors.UniqueViolation:
        raise HTTPException(status_code=409, detail="Username or email already exists.")


@app.post("/users/signin", status_code=200)
def login_user(user_info: SignIn, response: Response):
    try:
        token: str = signin_user(user_info)
    except ValueError:
        raise HTTPException(status_code=401, detail="Invalid credentials, please try again.")

    response.set_cookie(
        key="access_token",
        value=token,
        max_age=ACCESS_TOKEN_AGE * 60,
        httponly=True,
        samesite="lax",
        path="/",
    )
    return {"message": "Logged in", "status_code": 200}

@app.post("/users/signout", status_code=204)
def logout_user(response: Response):
    response.delete_cookie("access_token", path="/", httponly=True, samesite="lax")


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
