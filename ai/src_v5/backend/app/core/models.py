from pydantic import BaseModel, Field
from typing import List, Optional
from datetime import datetime

class HealthStatus(BaseModel):
    status: str
    timestamp: str
    uptime_seconds: Optional[int] = None
    memory_usage_percent: Optional[float] = None
    cpu_usage_percent: Optional[float] = None
    hostname: Optional[str] = None
    disk_usage: Optional[float] = None
    error: Optional[str] = None

class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=500, example="How do I inspect the hydraulic system?")
    session_id: Optional[str] = Field(None, example="session_12345")

class DocumentMetadata(BaseModel):
    page: Optional[int] = Field(None, example=42)
    source: Optional[str] = Field(None, example="genie_manual.pdf")
    chunk_number: Optional[int] = Field(None, example=3)

class SourceDocument(BaseModel):
    content: str = Field(..., example="Inspect hydraulic lines for leaks...")
    metadata: DocumentMetadata

class ChatResponse(BaseModel):
    answer: str = Field(..., example="To inspect the hydraulic system...")
    sources: List[SourceDocument] = []
    session_id: str = Field(..., example="session_12345")
    timestamp: datetime = Field(default_factory=datetime.utcnow)

class ErrorResponse(BaseModel):
    error: str = Field(..., example="Invalid request")
    details: Optional[str] = Field(None, example="Message cannot be empty")
    code: int = Field(..., example=400)

class MaintenanceStep(BaseModel):
    substep_id: str = Field(..., example="A-1")
    description: str = Field(..., example="Inspect the Operator's and Safety Manuals")
    time_duration: str = Field(..., example="8 hours")
    tools_required: Optional[List[str]] = Field(None, example=["torque wrench"])
    safety_notes: Optional[str] = Field(None, example="Wear safety goggles")

class MaintenanceScheduleResponse(BaseModel):
    steps: List[MaintenanceStep]
    total_steps: int = Field(..., example=15)
    schedule_type: str = Field(..., example="250-hour service")