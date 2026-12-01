import os
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from . import models  # noqa: F401  (registers tables)
from .database import Base, engine
from .routers import auth, billing, me, members, ops, people

Base.metadata.create_all(bind=engine)

app = FastAPI(title="FitTrack Gym Management API")

origins = [o.strip() for o in os.getenv("CORS_ORIGINS", "").split(",") if o.strip()]
app.add_middleware(CORSMiddleware, allow_origins=origins or ["*"],
                   allow_methods=["*"], allow_headers=["*"])

for r in (auth, members, people, billing, ops, me):
    app.include_router(r.router)


@app.get("/", tags=["Health"])
def root():
    return {"status": "ok", "app": "FitTrack API"}
