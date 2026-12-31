# =========================
# RAMPIO API (MYDFMESH) - ENTRYPOINT
# Vercel mencari file app.py dengan variabel top-level "app".
# Lokal: uvicorn app:app --reload --port 8040
# =========================
import logging
import traceback
from time import perf_counter

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from pymongo.errors import ConnectionFailure
from starlette.exceptions import HTTPException as StarletteHTTPException

from core.errors import AppError
from core.i18n import norm_lang, tr, vLangCtx
from core.response import res
from core.security import sCOOKIE_SESSION, session_cookie
from core.settings import get_settings, sNAME
from routers import auth, backups, cron, excel, feed, files, guest, health, links, logs, master, notifications, plan, projects, records, reports, trash, usage, users

logging.basicConfig(level=logging.INFO, format="%(levelname)s | %(name)s | %(message)s")
vLog = logging.getLogger("mydfmesh")


def create_app() -> FastAPI:
    vCfg = get_settings()
    bIsProd = vCfg.APP_ENV == "production"

    # Dokumentasi API (/api/docs) hanya aktif di development
    vApp = FastAPI(
        title=f"{sNAME} API",
        version="0.7.0",
        docs_url=None if bIsProd else "/api/docs",
        redoc_url=None,
        openapi_url=None if bIsProd else "/api/openapi.json",
    )

    # =========================
    # FORMAT ERROR STANDAR {Status, Message, Data}
    # =========================
    @vApp.exception_handler(AppError)
    async def _app_error(vRequest: Request, vError: AppError):
        return res(0, tr(vError.sCode, **vError.vArgs), {"Code": vError.sCode, **(vError.aData or {})}, vError.nHttp)

    @vApp.exception_handler(StarletteHTTPException)
    async def _http_error(vRequest: Request, vError: StarletteHTTPException):
        sCode = "NOT_FOUND" if vError.status_code == 404 else "INVALID_REQUEST"
        return res(0, tr(sCode), {"Code": sCode}, vError.status_code)

    @vApp.exception_handler(RequestValidationError)
    async def _validation_error(vRequest: Request, vError: RequestValidationError):
        return res(0, tr("INVALID_REQUEST"), {"Code": "INVALID_REQUEST"}, 422)

    # =========================
    # MIDDLEWARE: bahasa, CSRF, penangkap error terakhir, header keamanan, cookie sesi
    # =========================
    @vApp.middleware("http")
    async def _guard(vRequest: Request, call_next):
        nStart = perf_counter()
        vLangCtx.set(norm_lang(vRequest.headers.get("X-DFM-Lang")))

        # Proteksi CSRF: request yang mengubah data wajib membawa header X-DFM-Client
        if vRequest.method in ("POST", "PUT", "PATCH", "DELETE") and vRequest.headers.get("X-DFM-Client") != "web":
            return res(0, tr("FORBIDDEN"), {"Code": "FORBIDDEN"}, 403)

        try:
            vResponse = await call_next(vRequest)
        except ConnectionFailure as vError:
            vLog.error(f"Database | {vRequest.method} {vRequest.url.path} | {type(vError).__name__}")
            return res(0, tr("DB_DOWN"), {"Code": "DB_DOWN"}, 503)
        except OverflowError:  # nomor di alamat atau isian lebih besar dari yang bisa disimpan database
            return res(0, tr("INVALID_REQUEST"), {"Code": "INVALID_REQUEST"}, 422)
        except Exception as vError:
            vLog.error(f"Unhandled | {vRequest.method} {vRequest.url.path} | {vError!r}\n{traceback.format_exc()}")
            return res(0, tr("SERVER_ERROR"), {"Code": "SERVER_ERROR"}, 500)

        vResponse.headers["Server-Timing"] = f"app;dur={(perf_counter() - nStart) * 1000:.0f}"  # lama kerja server, terlihat di DevTools > Network > Timing
        vResponse.headers.setdefault("Cache-Control", "no-store")
        vResponse.headers.setdefault("X-Content-Type-Options", "nosniff")
        vResponse.headers.setdefault("X-Frame-Options", "DENY")
        vResponse.headers.setdefault("Referrer-Policy", "same-origin")

        sNewToken = getattr(vRequest.state, "sNewToken", None)
        if sNewToken and vResponse.status_code < 400:
            vResponse.set_cookie(value=sNewToken, **session_cookie())
        elif getattr(vRequest.state, "bClearCookie", False):
            vResponse.delete_cookie(sCOOKIE_SESSION, path="/")
        return vResponse

    # Daftar data menyusut sekitar 90%, jadi juga jauh dari batas 4,5 MB per jawaban di Vercel
    vApp.add_middleware(GZipMiddleware, minimum_size=2000, compresslevel=5)
    vApp.add_middleware(
        CORSMiddleware,
        allow_origins=[vCfg.FRONTEND_ORIGIN],
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
        allow_headers=["Content-Type", "X-DFM-Client", "X-DFM-Lang", "X-DFM-Active"],
    )

    # feed sebelum records: DELETE .../feed jangan terbaca sebagai menghapus data bernomor "feed"
    for vRouter in (health, auth, backups, trash, notifications, usage, projects, users, logs, master, plan, reports, feed, records, excel, files, links, guest, cron):
        vApp.include_router(vRouter.router)
    return vApp


app = create_app()
