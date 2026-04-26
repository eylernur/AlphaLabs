from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.database import init_db
from app.routers import feedback, hypotheses, library, pipeline, plans, recommendations


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    yield


app = FastAPI(
    title="AI Scientist",
    description="AI-powered tool that takes scientific hypotheses and generates complete experiment plans.",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(hypotheses.router)
app.include_router(pipeline.router)
app.include_router(feedback.router)
app.include_router(plans.router)
app.include_router(library.router)
app.include_router(recommendations.router)


@app.get("/health")
async def health():
    return {"status": "ok"}
