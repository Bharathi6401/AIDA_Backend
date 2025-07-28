from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.routes import chat, health
from app.core.config import Settings
import logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

settings = Settings()
# app/main.py (additional setup)
from app.services.chat_service import ChatService
from app.services.embedding_service import EmbeddingService
from app.services.retrieval_service import RetrievalService

def get_retrieval_service():
    vectordb = EmbeddingService.get_vector_db()
    return RetrievalService(vectordb)

def get_chat_service():
    return ChatService(get_retrieval_service())

app = FastAPI(title="Genie Maintenance Chatbot API")

# CORS configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(health.router)
app.include_router(chat.router, prefix="/api/v1/chat", tags=["chat"])