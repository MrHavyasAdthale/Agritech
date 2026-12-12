from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.api.agent import router as agent_router
from app.api.alerts import router as alerts_router
from app.api.arena import router as arena_router
from app.api.auth import router as auth_router
from app.api.demo import router as demo_router
from app.api.devices import router as devices_router
from app.api.observations import router as observations_router
from app.api.phase4 import router as phase4_router
from app.api.phase5 import router as phase5_router
from app.api.plots import router as plots_router
from app.api.rover_stream import prewarm_sim_stream, router as rover_stream_router
from app.core.database import Base, engine, ensure_schema_columns
from app.mqtt.client import MqttIngestionClient

mqtt_client = MqttIngestionClient()


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    ensure_schema_columns()
    try:
        from app.models.entities import Plot
        from app.core.database import SessionLocal

        with SessionLocal() as db:
            if db.query(Plot).count() == 0:
                from scripts.seed_demo import seed_demo

                seed_demo()
    except Exception:
        pass
    mqtt_client.start()
    prewarm_sim_stream()
    try:
        yield
    finally:
        mqtt_client.stop()


app = FastAPI(
    title="AgriSense API",
    version="0.1.0",
    description="Plot-centric smart farming backend (Phase 1).",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(plots_router)
app.include_router(devices_router)
app.include_router(alerts_router)
app.include_router(demo_router)
app.include_router(observations_router)
app.include_router(phase4_router)
app.include_router(phase5_router)
app.include_router(arena_router)
app.include_router(auth_router)
app.include_router(rover_stream_router)
app.include_router(agent_router)

_FLUTTER_WEB_DIR = Path(__file__).resolve().parent / "static" / "flutter_web"
if _FLUTTER_WEB_DIR.exists():
    app.mount("/app", StaticFiles(directory=str(_FLUTTER_WEB_DIR), html=True), name="flutter_web")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
