from typing import Annotated
from pydantic import BaseModel, EmailStr, ConfigDict, Field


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