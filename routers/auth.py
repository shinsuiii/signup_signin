from fastapi import APIRouter, Response, HTTPException, Cookie
from psycopg.errors import UniqueViolation
from typing import Annotated
from fastapi.responses import JSONResponse

from database.pool import DbConn
from database.signup import get_user, generate_user
from database.signin import ACCESS_AGE, REFRESH_AGE, authenticate, generate_jwt, generate_refresh_token, rotate_refresh_token, get_user_id, revoke_family
from schemas import UsernameStr, EmailStr, SignUp, SignIn


router = APIRouter()
REFRESH_PATH = "/auth"


@router.get("/users/signup")
async def check_user_exists(conn: DbConn, identifier: UsernameStr | EmailStr) -> None:
    return await get_user(conn, identifier)

@router.post("/users/signup", status_code=201)
async def create_user(conn: DbConn, user_info: SignUp) -> bool:
    try:
        return await generate_user(conn, user_info)
    except UniqueViolation:
        raise HTTPException(status_code=409, detail="Username or email already exists.")


@router.post("/users/signin", status_code=200)
async def login_user(response: Response, conn: DbConn, user_info: SignIn) -> dict:
    user: dict | None = await authenticate(conn, user_info.identifier, user_info.password)
    if user is None:
        raise HTTPException(status_code=401, detail="Invalid credentials, please try again.")
    
    access_token: str = generate_jwt(user)
    refresh_token: str = await generate_refresh_token(conn, user["id"])
    set_auth_cookies(response, access_token, refresh_token)

    return {"message": "Logged in", "status_code": 200}

@router.post("/auth/refresh")
async def refresh(response: Response, conn: DbConn, refresh_token: Annotated[str | None, Cookie()] = None):
    result: tuple[int, str] | None = await rotate_refresh_token(conn, refresh_token) if refresh_token else None
    user: dict | None = await get_user_id(conn, result[0]) if result else None

    if result is None or user is None:
        failed = JSONResponse({"detail": "Invalid refresh token"}, status_code=401)
        clear_auth_cookies(failed)
        return failed

    set_auth_cookies(response, generate_jwt(user), result[1])
    print("TOKEN REFRESHED!")
    return {"message": "Refreshed"}

@router.post("/auth/signout", status_code=204)
async def logout_user(response: Response, conn: DbConn, refresh_token: Annotated[str | None, Cookie()] = None) -> None:
    if refresh_token:
        await revoke_family(conn, refresh_token)
    clear_auth_cookies(response)


def set_auth_cookies(response: Response, access_token: str, refresh_token: str) -> None:
    response.set_cookie(
        key="access_token",
        value=access_token,
        # max_age=ACCESS_AGE * 60,
        max_age=10,
        httponly=True,
        samesite="strict",
        path="/",
    )
    response.set_cookie(
        key="refresh_token",
        value=refresh_token,
        # max_age=int(REFRESH_AGE.total_seconds()),
        max_age=60,
        httponly=True,
        samesite="strict",
        path=REFRESH_PATH,
    )

def clear_auth_cookies(response: Response) -> None:
    response.delete_cookie("access_token", path="/")
    response.delete_cookie("refresh_token", path=REFRESH_PATH)
