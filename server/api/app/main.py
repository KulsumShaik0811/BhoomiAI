from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .config import CORS_ORIGINS
from .database import Base, engine
from .routers import auth, soil

# Creates any missing tables on start (it never alters existing ones).
# Swap for Alembic migrations later.
Base.metadata.create_all(bind=engine)

app = FastAPI(title="BhoomiAI API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(soil.router)


@app.get("/health")
def health():
    return {"status": "ok"}
