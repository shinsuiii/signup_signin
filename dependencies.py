from typing import Annotated
from fastapi import Cookie
from fastapi.templating import Jinja2Templates
from schemas import NotAuthenticated

from database.signin import verify_jwt


templates = Jinja2Templates(directory="templates")


def get_current_user(access_token: Annotated[str | None, Cookie()] = None) -> dict | None:
    payload: dict | None = verify_jwt(access_token) if access_token else None
    if payload is None:
        raise NotAuthenticated()
    return payload