from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.openapi.docs import get_swagger_ui_html
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.datastructures import MutableHeaders

from app.config import CORS_ORIGINS, get_jwt_secret
from app.db import models
from app.db.database import Base, engine
from app.routes.auth import router as auth_router
from app.routes.devices import public_router, router
from app.services.device_service import DeviceAlreadyExistsError, DeviceNotFoundError


@asynccontextmanager
async def lifespan(app: FastAPI):
	get_jwt_secret()
	Base.metadata.create_all(bind=engine)
	yield


class SecurityHeadersMiddleware:
	def __init__(self, app):
		self.app = app

	async def __call__(self, scope, receive, send):
		async def send_with_headers(message):
			if message["type"] == "http.response.start":
				headers = MutableHeaders(scope=message)
				headers["X-Content-Type-Options"] = "nosniff"
				headers["X-Frame-Options"] = "DENY"
				headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
			await send(message)
		await self.app(scope, receive, send_with_headers)


swagger_ui_path = Path(__file__).resolve().parents[1] / "frontend" / "node_modules" / "swagger-ui-dist"
app = FastAPI(
	title="NetPulse", description="Device monitoring API", lifespan=lifespan,
	docs_url=None if swagger_ui_path.is_dir() else "/docs",
)
app.add_middleware(CORSMiddleware, allow_origins=list(CORS_ORIGINS), allow_credentials=False, allow_methods=["GET", "POST", "PATCH"], allow_headers=["Authorization", "Content-Type"])
app.add_middleware(SecurityHeadersMiddleware)


if swagger_ui_path.is_dir():
	app.mount("/swagger-assets", StaticFiles(directory=swagger_ui_path), name="swagger-assets")

	@app.get("/docs", include_in_schema=False)
	async def swagger_docs():
		return get_swagger_ui_html(
			openapi_url=app.openapi_url, title="NetPulse - Swagger UI",
			swagger_js_url="/swagger-assets/swagger-ui-bundle.js",
			swagger_css_url="/swagger-assets/swagger-ui.css",
			swagger_favicon_url="/swagger-assets/favicon-32x32.png",
		)


@app.exception_handler(DeviceAlreadyExistsError)
async def device_exists_handler(request: Request, error: DeviceAlreadyExistsError) -> JSONResponse:
	return JSONResponse(status_code=409, content={"detail": "Device ID already exists"})


@app.exception_handler(DeviceNotFoundError)
async def device_not_found_handler(request: Request, error: DeviceNotFoundError) -> JSONResponse:
	return JSONResponse(status_code=404, content={"detail": "Device not found"})


@app.exception_handler(RequestValidationError)
async def validation_error_handler(request: Request, error: RequestValidationError):
	if request.url.path == "/auth/login":
		return JSONResponse(status_code=422, content={"detail": "Invalid login request"})
	return await request_validation_exception_handler(request, error)


app.include_router(auth_router)
app.include_router(public_router)
app.include_router(router)