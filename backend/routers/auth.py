# =========================
# ENDPOINT AKUN (/api/auth/...): status, daftar, masuk, keluar, password, tampilan
# =========================
from time import monotonic, sleep
from typing import Literal

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field

from core.auth_deps import find_user, get_user
from core.database import get_db
from core.i18n import tr, vLangCtx
from core.response import res
from core.security import create_session_token, sCOOKIE_SESSION, session_cookie
from services.auth import auth_service, invite_service, pic_service, reset_service, username_service
from services.auth.user_common import public_user

router = APIRouter(prefix="/api/auth", tags=["auth"])
nSAME_SECONDS = 0.3  # lama jawaban "Lupa password"


class KeyIn(BaseModel):
    key: str = Field(max_length=60)


class RegisterIn(KeyIn):
    username: str = Field(max_length=100)
    displayName: str = Field(max_length=200)
    email: str = Field(max_length=200)
    password: str = Field(max_length=128)


class LoginIn(BaseModel):
    identity: str = Field(min_length=1, max_length=200)
    password: str = Field(min_length=1, max_length=128)


class ForgotIn(BaseModel):
    identity: str = Field(min_length=1, max_length=200)


class PasswordIn(BaseModel):
    oldPassword: str = Field(min_length=1, max_length=128)
    newPassword: str = Field(max_length=128)


class PrefsIn(BaseModel):
    theme: Literal["LIGHT", "DARK"]
    lang: Literal["ID", "EN"]


class AliasIn(BaseModel):
    text: str = Field(max_length=100)
    fix: bool = False


class UsernameIn(BaseModel):
    username: str = Field(max_length=100)
    password: str = Field(min_length=1, max_length=128)


class ResetIn(KeyIn):
    password: str = Field(max_length=128)


def _signed_in(pUser: dict):
    vResp = res(1, tr("OK"), {"State": "ACTIVE", "User": public_user(pUser)})
    vResp.set_cookie(value=create_session_token(pUser), **session_cookie())
    return vResp


def _signed_out(pRequest: Request):
    pRequest.state.sNewToken = None
    vResp = res(1, tr("OK"), {"State": "OUT"})
    vResp.delete_cookie(sCOOKIE_SESSION, path="/")
    return vResp


@router.get("/status")
def status(vRequest: Request):
    vUser = find_user(vRequest)
    return res(1, tr("OK"), {"State": "ACTIVE", "User": public_user(vUser)} if vUser else {"State": "OUT"})


@router.post("/invite/check")
def invite_check(vBody: KeyIn):
    invite_service.check_invite(get_db(), vBody.key)
    return res(1, tr("OK"))


@router.post("/register")
def register(vBody: RegisterIn):
    invite_service.register(get_db(), vBody.key, vBody.username, vBody.displayName, vBody.email, vBody.password, vLangCtx.get())
    return res(1, tr("OK"))


@router.post("/login")
def login(vBody: LoginIn):
    return _signed_in(auth_service.login(get_db(), vBody.identity, vBody.password))


@router.post("/logout")
def logout(vRequest: Request):
    return _signed_out(vRequest)


@router.post("/logout-all")
def logout_all(vRequest: Request, vUser: dict = Depends(get_user)):
    auth_service.logout_all(get_db(), vUser)
    return _signed_out(vRequest)


@router.put("/password")
def change_password(vBody: PasswordIn, vRequest: Request, vUser: dict = Depends(get_user)):
    vNew = auth_service.change_password(get_db(), vUser, vBody.oldPassword, vBody.newPassword)
    vRequest.state.sNewToken = None  # token lama sudah tidak berlaku
    return _signed_in(vNew)


@router.put("/username")
def change_username(vBody: UsernameIn, vUser: dict = Depends(get_user)):
    return res(1, tr("OK"), {"State": "ACTIVE", "User": public_user(username_service.change_own(get_db(), vUser, vBody.username, vBody.password))})


@router.get("/alias")
def get_alias(vUser: dict = Depends(get_user)):
    return res(1, tr("OK"), {"Alias": vUser.get("VALIAS") or "", "Team": pic_service.team_label(get_db())})


@router.put("/alias")
def set_alias(vBody: AliasIn, vUser: dict = Depends(get_user)):
    pic_service.set_alias(get_db(), vUser, vUser["IUSERID"], vBody.text, vBody.fix)
    return res(1, tr("OK"))


@router.post("/forgot")
def forgot(vBody: ForgotIn):
    nEnd = monotonic() + nSAME_SECONDS
    reset_service.ask_help(get_db(), vBody.identity)
    sleep(max(0, nEnd - monotonic()))  # lamanya selalu sama, supaya akun yang ada tidak bisa ditebak dari cepatnya jawaban
    return res(1, tr("OK"))


@router.post("/reset/check")
def reset_check(vBody: KeyIn):
    return res(1, tr("OK"), {"Username": reset_service.find_user(get_db(), vBody.key)["VUSERNAME"]})


@router.post("/reset")
def reset(vBody: ResetIn):
    reset_service.reset(get_db(), vBody.key, vBody.password)
    return res(1, tr("OK"))


@router.put("/prefs")
def prefs(vBody: PrefsIn, vUser: dict = Depends(get_user)):
    return res(1, tr("OK"), public_user(auth_service.save_prefs(get_db(), vUser, vBody.theme, vBody.lang)))
