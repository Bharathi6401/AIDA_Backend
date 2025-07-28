import streamlit as st
import requests
from datetime import datetime

# Configuration
BACKEND_URL = "http://localhost:8000/api/v1/chat"
PDF_PATH = "data/genie_manual_50_pages.pdf"

def initialize_session():
    """Initialize chat session"""
    if "session_id" not in st.session_state:
        st.session_state.session_id = str(hash(datetime.now()))
        st.session_state.chat_history = []
        st.session_state.pdf_processed = False

def display_chat():
    """Display chat messages"""
    for msg in st.session_state.chat_history:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])

def process_query(query: str):
    """Send query to backend and handle response"""
    try:
        response = requests.post(
            f"{BACKEND_URL}/ask",
            json={
                "message": query,
                "session_id": st.session_state.session_id
            },
            timeout=30
        ).json()
        
        st.session_state.chat_history.append({"role": "user", "content": query})
        st.session_state.chat_history.append({"role": "assistant", "content": response["answer"]})
        
    except Exception as e:
        st.error(f"Error communicating with backend: {str(e)}")

def main():
    st.set_page_config(
        page_title="Genie Maintenance Chatbot",
        page_icon="🤖",
        layout="wide"
    )
    
    st.title("🤖 Genie Z-45 Maintenance Chatbot")
    initialize_session()
    
    # Sidebar for PDF upload/status
    with st.sidebar:
        st.header("Document Status")
        if st.session_state.pdf_processed:
            st.success("✅ Manual processed and ready")
        else:
            st.warning("Processing maintenance manual...")
            try:
                response = requests.get(f"{BACKEND_URL}/health")
                if response.status_code == 200:
                    st.session_state.pdf_processed = True
                    st.rerun()
            except:
                pass
    
    display_chat()
    
    # Chat input
    if query := st.chat_input("Ask about Genie maintenance procedures..."):
        process_query(query)
        st.rerun()

if __name__ == "__main__":
    main()