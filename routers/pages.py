from typing import Annotated
from fastapi import APIRouter, Cookie, Depends, Request
from fastapi.responses import RedirectResponse

from database.signin import verify_jwt
from dependencies import templates, get_current_user


router = APIRouter()


@router.get("/")
def index(request: Request, access_token: Annotated[str | None, Cookie()] = None):
    if access_token and verify_jwt(access_token) is not None:
        return RedirectResponse(url="/users/profile", status_code=307)
    return templates.TemplateResponse(request=request, name="index.html")

@router.get("/users/profile", status_code=200)
def profile(request: Request, user: Annotated[dict, Depends(get_current_user)]):
    return templates.TemplateResponse(request=request, name="profile.html", context={"user": user})