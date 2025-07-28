from fastapi import APIRouter
from fastapi.responses import JSONResponse
from datetime import datetime
import psutil
import os
import socket
from typing import Dict, Any
from app.core.models import HealthStatus

router = APIRouter()

def get_system_stats() -> Dict[str, Any]:
    """Collect system health metrics with error handling"""
    try:
        return {
            "status": "healthy",
            "timestamp": datetime.utcnow().isoformat(),
            "uptime_seconds": int(datetime.now().timestamp() - psutil.boot_time()),
            "memory_usage_percent": psutil.virtual_memory().percent,
            "cpu_usage_percent": psutil.cpu_percent(interval=1),
            "hostname": socket.gethostname(),
            "disk_usage": psutil.disk_usage('/').percent
        }
    except Exception as e:
        return {
            "status": "degraded",
            "error": str(e),
            "timestamp": datetime.utcnow().isoformat()
        }

@router.get("/health", response_model=HealthStatus)
async def health_check():
    """Comprehensive health check endpoint"""
    stats = get_system_stats()
    status_code = 200 if stats["status"] == "healthy" else 503
    return JSONResponse(content=stats, status_code=status_code)

@router.get("/version")
async def version():
    """Get current API version"""
    return JSONResponse({
        "version": os.getenv("APP_VERSION", "1.0.0"),
        "build": os.getenv("BUILD_NUMBER", "dev")
    })