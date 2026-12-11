import os
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from app.core.config import settings
from app.core.logging import logger
from app.db.session import init_db
from app.services.rag_service import rag_service
from app.api import auth, chat, tickets, kb, approvals, metrics, agent

# Initialize DB on module load
init_db()

@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("FastAPI service online and ready.")
    yield
    logger.info("FastAPI service shutting down.")

app = FastAPI(
    title=settings.PROJECT_NAME,
    description="Agentic AI Customer Support and Autonomous Ticket Resolution System",
    version="1.0.0",
    lifespan=lifespan
)

# CORS Middleware
cors_origins = settings.cors_origins_list
allow_all = "*" in cors_origins
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"] if allow_all else cors_origins,
    allow_credentials=not allow_all,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Global Exception Handler
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.error(f"Unhandled exception at {request.url.path}: {exc}", exc_info=True)
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"detail": "An internal server error occurred. The incident has been logged."}
    )

# Health endpoints
@app.get("/health", tags=["Health"])
@app.get("/api/health", tags=["Health"])
def health_check():
    return {
        "status": "healthy",
        "service": settings.PROJECT_NAME,
        "environment": settings.ENVIRONMENT
    }

# Register API Routers under /api
api_prefix = "/api"
app.include_router(auth.router, prefix=api_prefix)
app.include_router(chat.router, prefix=api_prefix)
app.include_router(tickets.router, prefix=api_prefix)
app.include_router(kb.router, prefix=api_prefix)
app.include_router(approvals.router, prefix=api_prefix)
app.include_router(metrics.router, prefix=api_prefix)
app.include_router(agent.router, prefix=api_prefix)

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True)
