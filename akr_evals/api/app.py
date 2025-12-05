"""FastAPI application for AKR-Evals REST API."""

import os
import time
from contextlib import asynccontextmanager

import structlog
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from akr_evals.api.routes import router

logger = structlog.get_logger()


@asynccontextmanager
async def lifespan(_app: FastAPI):  # noqa: ANN201
    """Lifespan context manager for startup/shutdown events."""
    # Startup
    logger.info("api_startup", message="AKR-Evals API starting")
    yield
    # Shutdown
    logger.info("api_shutdown", message="AKR-Evals API shutting down")


# Create FastAPI app
app = FastAPI(
    title="AKR-Evals API",
    description="REST API for AKR evaluation infrastructure",
    version="0.1.0",
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
    lifespan=lifespan,
)

# Configure CORS
# SECURITY: Get allowed origins from environment variable
# Development default allows localhost on common ports
# Production should set: export CORS_ALLOWED_ORIGINS="https://akr-evals.company.com"
cors_origins_str = os.getenv(
    "CORS_ALLOWED_ORIGINS",
    "http://localhost:3000,http://localhost:8080,http://localhost:8000,http://127.0.0.1:3000,http://127.0.0.1:8080,http://127.0.0.1:8000",
)
# Filter out empty strings and strip whitespace
ALLOWED_ORIGINS = [origin.strip() for origin in cors_origins_str.split(",") if origin.strip()]

logger.info("cors_configuration", allowed_origins=ALLOWED_ORIGINS)

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,  # Restricted to specific origins
    allow_credentials=True,
    allow_methods=["GET", "POST", "OPTIONS"],  # Only methods we use
    allow_headers=["Content-Type", "Authorization"],  # Specific headers
    max_age=3600,  # Cache preflight for 1 hour
)


# Request logging middleware
@app.middleware("http")
async def log_requests(request: Request, call_next):  # noqa: ANN001, ANN201
    """Log all HTTP requests with timing."""
    start_time = time.time()

    # Log request
    logger.info(
        "http_request_start",
        method=request.method,
        path=request.url.path,
        client=request.client.host if request.client else None,
    )

    # Process request
    try:
        response = await call_next(request)
        duration = time.time() - start_time

        # Log response
        logger.info(
            "http_request_complete",
            method=request.method,
            path=request.url.path,
            status_code=response.status_code,
            duration_ms=int(duration * 1000),
        )

        return response
    except Exception as e:
        duration = time.time() - start_time
        logger.error(
            "http_request_error",
            method=request.method,
            path=request.url.path,
            error=str(e),
            duration_ms=int(duration * 1000),
        )
        raise


# Health check endpoint
@app.get("/health", tags=["Health"])
async def health_check():  # noqa: ANN201
    """Health check endpoint."""
    return JSONResponse(
        content={
            "status": "healthy",
            "service": "akr-evals-api",
            "version": "0.1.0",
        }
    )


# Include API routes
app.include_router(router, prefix="/api/v1")
