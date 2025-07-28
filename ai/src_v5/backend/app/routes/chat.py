from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from app.services.chat_service import ChatService
from app.services.retrieval_service import RetrievalService
from app.services.embedding_service import EmbeddingService
from app.core.models import ChatRequest, ChatResponse
import traceback

from typing import Optional
import uuid

router = APIRouter()

def get_retrieval_service():
    vectordb = EmbeddingService.get_vector_db()
    return RetrievalService(vectordb)

def get_chat_service(retrieval_service: RetrievalService = Depends(get_retrieval_service)):
    return ChatService(retrieval_service)

class ChatRequest(BaseModel):
    message: str
    session_id: Optional[str] = None

class ChatResponse(BaseModel):
    answer: str
    sources: list
    session_id: str

@router.post("/ask", response_model=ChatResponse)
async def ask_question(
    request: ChatRequest,
    chat_service: ChatService = Depends(get_chat_service)
):
    try:
        session_id = request.session_id or str(uuid.uuid4())
        result = chat_service.process_message(session_id, request.message)
        
        if not result or "answer" not in result:
            raise HTTPException(status_code=400, detail="Invalid response from chat service")

        return ChatResponse(
            answer=result["answer"],
            sources=result["source_documents"],
            session_id=session_id
        )
    except Exception as e:
        #raise HTTPException(status_code=500, detail=str(e))
        traceback.print_exc()  # Log the full error
        raise HTTPException(
            status_code=500,
            detail=f"Failed to process question: {str(e)}"
        )