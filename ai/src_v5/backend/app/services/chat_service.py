from typing import Dict, Any
from app.services.retrieval_service import RetrievalService
from app.core.memory import get_conversation_memory

class ChatService:
    def __init__(self, retrieval_service):
        self.retrieval_service = retrieval_service
        self.active_chains = {}  # Stores active conversation chains

    def process_message(self, session_id: str, message: str) -> dict :
        if session_id not in self.active_chains:
            self.active_chains[session_id] = self.retrieval_service.build_chain(session_id)
            
        chain = self.active_chains[session_id]
        response = chain({"question": message})

        #source document
        source_docs = response.get("source_documents", [])
        
        return {
            "answer": response["answer"],
            "source_documents": [
                {
                    "page_content": doc.page_content,
                    "metadata": doc.metadata
                } 
                for doc in source_docs
            ]
        }