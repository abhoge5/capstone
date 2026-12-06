from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.openapi.docs import get_swagger_ui_html
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from app.db import models
from app.db.database import Base, engine
from app.routes.devices import router
from app.services.device_service import DeviceAlreadyExistsError, DeviceNotFoundError


@asynccontextmanager
async def lifespan(app: FastAPI):
	Base.metadata.create_all(bind=engine)
	yield


swagger_ui_path = Path(__file__).resolve().parents[1] / "frontend" / "node_modules" / "swagger-ui-dist"
app = FastAPI(
	title="NetPulse", description="Device monitoring API", lifespan=lifespan,
	docs_url=None if swagger_ui_path.is_dir() else "/docs",
)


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


app.include_router(router)