from langchain.memory import ConversationBufferMemory
from langchain.memory import RedisChatMessageHistory
from app.core.config import settings
import redis

def get_redis_connection():
    return redis.Redis(
        host=settings.REDIS_HOST,
        port=settings.REDIS_PORT,
        password=settings.REDIS_PASSWORD
    )

def get_conversation_memory(session_id: str):
    message_history = RedisChatMessageHistory(
        url=f"redis://{settings.REDIS_HOST}:{settings.REDIS_PORT}",
        ttl=3600,  # 1 hour expiration
        session_id=session_id
    )
    
    return ConversationBufferMemory(
        memory_key="chat_history",
        chat_memory=message_history,
        return_messages=True
    )