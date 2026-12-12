from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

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


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
