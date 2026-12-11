from contextlib import asynccontextmanager
from fastapi import FastAPI, Depends
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware

from app.database import Base, engine
from app import models  # noqa: F401 - registers model metadata
from app.routers import payments, callbacks, refunds, wallets, settlements, reconciliation

limiter = Limiter(key_func=get_remote_address, default_limits=["120/minute"])


@asynccontextmanager
async def lifespan(app: FastAPI):
    # For a learning project this creates tables automatically.
    # Use Alembic migrations for production deployments.
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(
    title="High-Concurrency Financial Transaction Processing System",
    version="1.0.0",
    description="Educational backend project demonstrating reliable payment processing patterns.",
    lifespan=lifespan,
)
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
app.add_middleware(SlowAPIMiddleware)

app.include_router(payments.router)
app.include_router(callbacks.router)
app.include_router(refunds.router)
app.include_router(wallets.router)
app.include_router(settlements.router)
app.include_router(reconciliation.router)


@app.get("/")
def health_check():
    return {"message": "Payment Processing System Running", "status": "healthy"}
