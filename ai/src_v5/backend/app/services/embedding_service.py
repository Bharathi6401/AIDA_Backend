# app/services/embedding_service.py
from langchain.vectorstores import Chroma
from langchain.embeddings import HuggingFaceEmbeddings
from app.core.config import settings

class EmbeddingService:
    @staticmethod
    def get_vector_db():
        embedding_model = HuggingFaceEmbeddings(
            model_name=settings.EMBEDDING_MODEL
        )
        
        return Chroma(
            persist_directory=settings.VECTOR_DB_PATH,
            embedding_function=embedding_model
        )