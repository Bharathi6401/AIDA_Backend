from langchain.chains import ConversationalRetrievalChain
from langchain_groq import ChatGroq
from langchain.prompts import PromptTemplate
from app.core.config import settings
from app.core.memory import get_conversation_memory

class RetrievalService:
    def __init__(self, vectordb):
        self.vectordb = vectordb
        self.llm = ChatGroq(
            groq_api_key=settings.GROQ_API_KEY,
            model_name="llama-3.1-8b-instant",
            temperature=0.3
        )

    def get_retriever(self):
        return self.vectordb.as_retriever(
            search_type="similarity",
            search_kwargs={"k": 3}
        )

    def build_chain(self, session_id: str):
        prompt_template = """
        [INST]
        You are a knowledgeable maintenance assistant for Genie Z-45 boom lifts.
        Provide accurate, technical answers based on the manual.
        
        Context: {context}
        Chat History: {chat_history}
        Question: {question}
        
        Answer in this format:
        - Main Answer: [concise response]
        - Reference: [page number if available]
        - Safety Notes: [if applicable]
        [/INST]
        """
        
        prompt = PromptTemplate(
            template=prompt_template,
            input_variables=["context", "question", "chat_history"]
        )
        
        memory = get_conversation_memory(session_id)
        
        return ConversationalRetrievalChain.from_llm(
            llm=self.llm,
            retriever=self.get_retriever(),
            memory=memory,
            combine_docs_chain_kwargs={"prompt": prompt},
            verbose=True
        )