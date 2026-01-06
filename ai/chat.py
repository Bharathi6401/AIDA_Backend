# chat.py - Interactive Step-by-Step Procedure Guide with OpenAI

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import logging
import time
import json
import os
from pathlib import Path
import numpy as np
import faiss
from sentence_transformers import SentenceTransformer, CrossEncoder
from typing import List, Dict, Optional
import hashlib
import pickle
import traceback
import re
from openai import OpenAI
from datetime import datetime
import uuid

# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="Interactive Procedure Guide API", version="2.0.0")

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize OpenAI client
OPENAI_API_KEY = os.getenv("GAI_API_KEY", "none")
openai_client = OpenAI(api_key=OPENAI_API_KEY)

class AdvancedSemanticSearch:
    def __init__(self, input_data: Dict, model_name: str = 'all-MiniLM-L6-v2', 
                 cross_encoder_name: str = 'cross-encoder/ms-marco-MiniLM-L-6-v2',
                 cache_dir: str = './vector_cache'):
        self.input_data = input_data
        self.model_name = model_name
        self.cross_encoder_name = cross_encoder_name
        self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(exist_ok=True)
        
        self.data = self._transform_input_data(input_data)
        if not self.data:
            raise ValueError("No valid procedures found after transformation. Check input data.")
        self.bi_encoder = SentenceTransformer(model_name)
        self.cross_encoder = CrossEncoder(cross_encoder_name)
        self.data_hash = self._generate_data_hash()
        self.index, self.title_embeddings = self._load_or_create_index()
        if self.index is None or self.title_embeddings is None:
            raise ValueError("Failed to initialize FAISS index. Check logs for details.")
        
        self.title_to_content = {item['title']: item['content'] for item in self.data}
        self.title_to_metadata = {item['title']: item.get('metadata', {}) for item in self.data}
        self.title_to_full_procedure = {item['title']: item['full_procedure'] for item in self.data}
        self.title_to_description = {item['title']: item['description'] for item in self.data}
        self.title_to_notes = {item['title']: item['notes'] for item in self.data}
        self.title_to_time_interval = {item['title']: item['time_interval'] for item in self.data}
        self.title_to_day_interval = {item['title']: item['day_interval'] for item in self.data}

    def _transform_input_data(self, input_data: Dict) -> List[Dict]:
        transformed_data = []
        for procedure in input_data.get('procedures', []):
            if not procedure.get('title') or not isinstance(procedure['title'], str) or not procedure['title'].strip():
                logger.warning(f"Skipping procedure with invalid title: {procedure.get('title')}")
                continue
            if not procedure.get('description') or not isinstance(procedure['description'], str) or not procedure['description'].strip():
                logger.warning(f"Skipping procedure with invalid description: {procedure.get('description')}")
                continue
            if not procedure.get('steps') or not isinstance(procedure['steps'], list) or len(procedure['steps']) == 0:
                logger.warning(f"Skipping procedure with invalid steps: {procedure.get('steps')}")
                continue
            title = procedure['title'].strip()
            search_content = (
                [procedure['description']] + 
                procedure['steps'] + 
                [procedure.get('notes', '')]
            )
            transformed_data.append({
                'title': title,
                'content': search_content,
                'description': procedure['description'],
                'notes': procedure.get('notes', ''),
                'time_interval': procedure.get('time_interval', 0),
                'day_interval': procedure.get('day_interval', 0),
                'full_procedure': procedure,
                'metadata': {
                    'code': procedure.get('code', ''),
                    'type': 'procedure',
                    'time_interval': procedure.get('time_interval', 0),
                    'day_interval': procedure.get('day_interval', 0),
                    'schedule_category': procedure.get('schedule_category', ''),
                    'machine_id': procedure.get('machine_id', '')
                }
            })
        if not transformed_data:
            logger.error("No valid procedures found after transformation. Check extracted_procedures_*.json.")
        return transformed_data

    def _generate_data_hash(self) -> str:
        data_str = json.dumps(self.input_data, sort_keys=True)
        return hashlib.md5(data_str.encode()).hexdigest()

    def _get_cache_path(self, suffix: str) -> Path:
        return self.cache_dir / f"{self.model_name}_{self.data_hash}_{suffix}.pkl"

    def _load_or_create_index(self):
        index_path = self._get_cache_path("index")
        embeddings_path = self._get_cache_path("embeddings")
        
        try:
            if index_path.exists() and embeddings_path.exists():
                logger.info("Loading cached index and embeddings...")
                with open(embeddings_path, 'rb') as f:
                    title_embeddings = pickle.load(f)
                index = faiss.read_index(str(index_path))
                logger.info(f"Loaded FAISS index with {index.ntotal} vectors, dimension {index.d}")
                return index, title_embeddings
            else:
                raise FileNotFoundError("Cache files not found, generating new index.")
        except Exception as e:
            logger.info(f"Failed to load cached index: {str(e)}. Regenerating index...")
            if not self.data:
                logger.error("No valid procedures available to generate index.")
                return None, None
            
            titles = [item["title"] for item in self.data if item["title"] and isinstance(item["title"], str) and item["title"].strip()]
            if not titles:
                logger.error("No valid titles found for indexing. Check debug_logs/invalid_procedure.txt.")
                return None, None
            
            try:
                logger.info(f"Encoding {len(titles)} titles for FAISS index: {titles}")
                title_embeddings = self.bi_encoder.encode(titles, show_progress_bar=True)
                if title_embeddings.size == 0:
                    logger.error("Encoded embeddings are empty.")
                    return None, None
                
                logger.info(f"Generated embeddings with shape: {title_embeddings.shape}")
                if not isinstance(title_embeddings, np.ndarray):
                    logger.error(f"Embeddings are not a numpy array: {type(title_embeddings)}")
                    return None, None
                
                # Check for NaN or infinite values
                if np.any(np.isnan(title_embeddings)) or np.any(np.isinf(title_embeddings)):
                    logger.error("Embeddings contain NaN or infinite values.")
                    self._log_debug("faiss_index_error.txt", f"Error: Embeddings contain NaN or infinite values\nTitles: {titles}\nEmbeddings shape: {title_embeddings.shape}")
                    return None, None
                
                faiss.normalize_L2(title_embeddings)
                dimension = title_embeddings.shape[1]
                logger.info(f"Creating FAISS index with dimension: {dimension}")
                index = faiss.IndexFlatIP(dimension)
                index.add(title_embeddings)
                logger.info(f"Added {index.ntotal} vectors to FAISS index")
                
                # Save index and embeddings
                try:
                    faiss.write_index(index, str(index_path))
                    with open(embeddings_path, 'wb') as f:
                        pickle.dump(title_embeddings, f)
                    logger.info(f"Successfully saved FAISS index to {index_path} and embeddings to {embeddings_path}")
                except Exception as e:
                    logger.error(f"Failed to save FAISS index or embeddings: {str(e)}\n{traceback.format_exc()}")
                    self._log_debug("faiss_index_error.txt", f"Error saving index/embeddings: {str(e)}\n{traceback.format_exc()}\nTitles: {titles}\nEmbeddings shape: {title_embeddings.shape}")
                    return None, None
                
                return index, title_embeddings
            except Exception as e:
                logger.error(f"Failed to create FAISS index: {str(e)}\n{traceback.format_exc()}\nEmbeddings shape: {title_embeddings.shape if 'title_embeddings' in locals() else 'N/A'}")
                self._log_debug("faiss_index_error.txt", f"Error: {str(e)}\n{traceback.format_exc()}\nTitles: {titles}\nEmbeddings shape: {title_embeddings.shape if 'title_embeddings' in locals() else 'N/A'}")
                return None, None
    
    def _log_debug(self, filename: str, content: str):
        """Save debug information to file"""
        path = self.cache_dir / filename
        with open(path, "a", encoding="utf-8") as f:
            f.write(content + "\n")

    def search(self, query: str, top_k: int = 5, similarity_threshold: float = 0.5,
               rerank: bool = True, filters: Optional[Dict] = None,
               time_interval: Optional[int] = None, day_interval: Optional[int] = None) -> List[Dict]:
        if self.index is None or self.title_embeddings is None:
            raise ValueError("Search index is not initialized. Please upload a PDF first.")
        
        all_filters = filters.copy() if filters else {}
        if time_interval is not None:
            all_filters['time_interval'] = time_interval
        if day_interval is not None:
            all_filters['day_interval'] = day_interval

        start_time = time.time()
        query_embedding = self.bi_encoder.encode([query])
        faiss.normalize_L2(query_embedding)
        
        D, I = self.index.search(query_embedding, top_k * 3)
        
        bi_encoder_time = time.time() - start_time
        start_time = time.time()
        
        candidates = []
        for idx, score in zip(I[0], D[0]):
            if idx == -1 or score < similarity_threshold:
                continue
            
            title = self.data[idx]["title"]
            metadata = self.title_to_metadata[title]
            
            if all_filters and not self._matches_filters(metadata, all_filters):
                continue
                
            candidates.append({
                "title": title,
                "content": self.title_to_content[title],
                "description": self.title_to_description[title],
                "notes": self.title_to_notes[title],
                "full_procedure": self.title_to_full_procedure[title],
                "bi_encoder_score": float(score),
                "metadata": metadata
            })
            
            if len(candidates) >= top_k:
                break
        
        cross_encoder_time = 0
        if rerank and candidates:
            cross_start = time.time()
            pairs = [(query, f"{cand['title']}: {' '.join(cand['content'][:3])}") for cand in candidates]
            cross_scores = self.cross_encoder.predict(pairs)
            
            for i, score in enumerate(cross_scores):
                candidates[i]["cross_encoder_score"] = float(score)
            
            candidates.sort(key=lambda x: x["cross_encoder_score"], reverse=True)
            cross_encoder_time = time.time() - cross_start
        
        results = candidates[:top_k]
        for result in results:
            result["search_time"] = {
                "bi_encoder_ms": bi_encoder_time * 1000,
                "cross_encoder_ms": cross_encoder_time * 1000,
                "total_ms": (bi_encoder_time + cross_encoder_time) * 1000
            }
        
        return results

    def _matches_filters(self, metadata: Dict, filters: Dict) -> bool:
        for key, value in filters.items():
            if key not in metadata:
                return False
            if isinstance(value, (list, tuple)) and len(value) == 2:
                if not (value[0] <= metadata[key] <= value[1]):
                    return False
            elif metadata[key] != value:
                return False
        return True

# Global search system variable
search_system = None

# Conversation state storage (in production, use Redis or database)
conversation_states: Dict[str, Dict] = {}

def _get_search_directories() -> List[str]:
    """Return list of directories to search for extracted_procedures_*.json.
    Can be configured via env var PROCEDURES_DIRS (comma-separated).
    Defaults to current dir, output/, and ai/output/.
    """
    env_dirs = os.getenv("PROCEDURES_DIRS", ".,output,ai/output").split(",")
    # Normalize and de-duplicate while preserving order
    normalized: List[str] = []
    seen = set()
    for d in env_dirs:
        d = d.strip()
        if not d:
            continue
        if d not in seen:
            normalized.append(d)
            seen.add(d)
    return normalized

def initialize_search_system():
    """Initialize search system from existing JSON files"""
    global search_system
    try:
        # Look across configured directories for JSON files
        search_directories = _get_search_directories()
        json_files = []
        
        for directory in search_directories:
            if os.path.exists(directory):
                files_in_dir = [
                    os.path.join(directory, f) 
                    for f in os.listdir(directory) 
                    if f.startswith('extracted_procedures_') and f.endswith('.json')
                ]
                json_files.extend(files_in_dir)
        
        if json_files:
            # Get the most recently modified JSON file
            latest_json = max(json_files, key=lambda x: os.path.getmtime(x))
            logger.info(f"Found existing JSON file: {latest_json}")
            
            with open(latest_json, 'r', encoding='utf-8') as f:
                new_input_data = json.load(f)
            
            if new_input_data.get("procedures"):
                search_system = AdvancedSemanticSearch(new_input_data)
                logger.info(f"Successfully reloaded search system with {len(new_input_data['procedures'])} procedures from {latest_json}")
            else:
                logger.warning(f"No valid procedures found in existing JSON file: {latest_json}")
                search_system = None
        else:
            logger.info("No existing JSON files found. Search system remains uninitialized.")
            logger.info(f"Searched in directories: {search_directories}")
            search_system = None
            
    except Exception as e:
        logger.error(f"Failed to initialize search_system from existing data: {str(e)}")
        logger.error(f"Exception details: {traceback.format_exc()}")
        search_system = None

# Run initialization on startup
initialize_search_system()

# Request/Response Models
class ChatRequest(BaseModel):
    message: str
    user_id: Optional[int] = None
    task_message: Optional[str] = None

def get_or_create_session_id(user_id: Optional[int]) -> str:
    """Generate or retrieve session ID for conversation tracking based on user_id.
    If user_id is provided, finds existing active session for that user.
    Otherwise, creates a new session.
    """
    # If user_id is provided, check for existing active session
    if user_id:
        # Look for existing active session for this user
        current_time = time.time()
        for session_id, state in conversation_states.items():
            if state.get('user_id') == user_id:
                # Check if session is still active (not expired - 1 hour)
                if current_time - state.get('created_at', 0) < 3600:
                    logger.info(f"Found existing session {session_id} for user {user_id}")
                    return session_id
        
        # No active session found, create new one
        new_session_id = f"user_{user_id}_{int(time.time())}"
        logger.info(f"Created new session {new_session_id} for user {user_id}")
        return new_session_id
    
    # No user_id, create anonymous session
    new_session_id = f"session_{uuid.uuid4().hex[:8]}"
    logger.info(f"Created anonymous session {new_session_id}")
    return new_session_id

def get_conversation_state(session_id: str) -> Optional[Dict]:
    """Get conversation state for a session"""
    return conversation_states.get(session_id)

def save_conversation_state(session_id: str, state: Dict):
    """Save conversation state for a session"""
    conversation_states[session_id] = state
    # Clean up old sessions (older than 1 hour)
    current_time = time.time()
    to_remove = [sid for sid, s in conversation_states.items() 
                 if current_time - s.get('created_at', 0) > 3600]
    for sid in to_remove:
        del conversation_states[sid]

def clear_conversation_state(session_id: str):
    """Clear conversation state"""
    if session_id in conversation_states:
        del conversation_states[session_id]

def extract_step_number(message: str) -> Optional[int]:
    """Extract step number from user message if they're asking for a specific step"""
    message_lower = message.lower()
    
    # Patterns to match: "step 3", "step3", "show step 3", "return step 3", "step 3 i need", etc.
    patterns = [
        r'step\s*(\d+)',
        r'step\s*number\s*(\d+)',
        r'step\s*#\s*(\d+)',
        r'(\d+)\s*step',
    ]
    
    for pattern in patterns:
        match = re.search(pattern, message_lower)
        if match:
            try:
                step_num = int(match.group(1))
                return step_num
            except (ValueError, IndexError):
                continue
    
    return None

def generate_openai_response(user_message: str, procedure: Dict, current_step: int, 
                            completed_steps: List[int], context: str, is_step_presentation: bool = True) -> str:
    """Generate AI response using OpenAI API"""
    try:
        steps = procedure.get('steps', [])
        total_steps = len(steps)
        
        # Build system prompt
        system_prompt = f"""You are a helpful assistant guiding users through maintenance procedures step-by-step.
        
Procedure: {procedure.get('title', 'Unknown')}
Description: {procedure.get('description', '')}
Total Steps: {total_steps}

Your role:
1. Guide users through each step one at a time
2. After presenting each step, ask "Is this step completed or not? Please respond with: done, completed, or finished"
3. Wait for user confirmation (only accept: done, completed, or finished) before proceeding
4. Be encouraging and clear
5. When all steps are completed, congratulate them and ask for feedback

Current context: {context}
Completed steps: {completed_steps}
Current step number: {current_step}
"""
        
        if is_step_presentation:
            # Build user message for presenting a step
            user_prompt = f"""Present Step {current_step + 1}: {steps[current_step] if current_step < total_steps else 'All steps completed'}

Instructions:
- Present the step clearly
- After the step, ask: "Is this step completed or not? Please respond with: done, completed, or finished"
- Keep response concise and friendly
- Format: "Step {current_step + 1} - [step text]\n\nIs this step completed or not? Please respond with: done, completed, or finished"
"""
        else:
            # Build user message for handling user response
            user_prompt = f"""User said: "{user_message}"

Current step: Step {current_step + 1} - {steps[current_step] if current_step < total_steps else 'All steps completed'}

Instructions:
- If user said "done", "completed", or "finished", acknowledge and move to next step
- If user said anything else, remind them: "Please confirm if this step is completed. Respond with: done, completed, or finished"
- If all steps are done, congratulate and ask for feedback
- Keep responses concise
"""
        
        response = openai_client.chat.completions.create(
            model="gpt-3.5-turbo",
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt}
            ],
            temperature=0.7,
            max_tokens=200
        )
        
        return response.choices[0].message.content.strip()
        
    except Exception as e:
        logger.error(f"OpenAI API error: {str(e)}")
        # Fallback response
        if current_step < len(procedure.get('steps', [])):
            step_text = procedure['steps'][current_step]
            return f"Step {current_step + 1} - {step_text}\n\nIs this step completed or not? Please respond with: done, completed, or finished"
        else:
            return "✅ Task completed! Would you like to provide feedback?"

@app.post("/v1/chat/ask")
async def chat(query: ChatRequest):
    global search_system
    try:
        if search_system is None:
            initialize_search_system()
            if search_system is None:
                raise HTTPException(
                    status_code=400,
                    detail=(
                        "No PDF has been uploaded yet or index is not built. "
                        "Run extraction so that extracted_procedures_*.json exists in one of: "
                        f"{_get_search_directories()} or call /api/v1/reload_search."
                    ),
                )
        
        message = query.message.strip()  # Keep original case for better context
        user_id = query.user_id
        task_message = query.task_message.strip() if query.task_message else None
        
        if not message:
            raise HTTPException(status_code=400, detail="Query message cannot be empty.")
        
        # Auto-generate session_id internally (users don't need to provide it)
        # This will find existing active session for user_id or create a new one
        session_id = get_or_create_session_id(user_id)
        
        # Get or initialize conversation state
        state = get_conversation_state(session_id)
        
        # Check if user wants to start a new conversation
        message_lower = message.lower()
        if state and message_lower in ['new', 'reset', 'start over', 'restart']:
            clear_conversation_state(session_id)
            state = None
        
        # If we have an active procedure session
        if state and state.get('procedure'):
            procedure = state['procedure']
            current_step = state.get('current_step', 0)
            completed_steps = state.get('completed_steps', [])
            steps = procedure.get('steps', [])
            
            # Check if user is asking for a specific step number
            requested_step = extract_step_number(message)
            
            if requested_step is not None:
                # User is asking for a specific step
                requested_step_index = requested_step - 1  # Convert to 0-based index
                
                if requested_step_index < 0 or requested_step_index >= len(steps):
                    # Step number out of range
                    error_message = f"Step {requested_step} does not exist. This procedure has {len(steps)} steps. Please request a step between 1 and {len(steps)}."
                    
                    return {
                        "reply": error_message,
                        "current_step": current_step + 1,
                        "total_steps": len(steps),
                        "step_text": steps[current_step] if current_step < len(steps) else None,
                        "completed_steps": completed_steps,
                        "status": "error",
                        "session_id": session_id,
                        "procedure_code": procedure.get('code', ''),
                        "procedure_title": procedure.get('title', ''),
                        "requested_step": requested_step,
                        "error": "step_out_of_range"
                    }
                
                # Check if step is completed
                if requested_step_index in completed_steps:
                    # Step is completed - show it
                    step_text = steps[requested_step_index]
                    reply_message = f"Step {requested_step} (Completed):\n{step_text}\n\nThis step has been completed."
                    
                    return {
                        "reply": reply_message,
                        "current_step": current_step + 1,
                        "total_steps": len(steps),
                        "step_text": steps[current_step] if current_step < len(steps) else None,
                        "completed_steps": completed_steps,
                        "status": "viewing_completed_step",
                        "session_id": session_id,
                        "procedure_code": procedure.get('code', ''),
                        "procedure_title": procedure.get('title', ''),
                        "requested_step": requested_step,
                        "requested_step_text": step_text,
                        "is_completed": True
                    }
                
                # Check if step is current step
                elif requested_step_index == current_step:
                    # Step is current - show it
                    step_text = steps[requested_step_index]
                    reply_message = f"Step {requested_step} (Current Step):\n{step_text}\n\nIs this step completed or not? Please respond with: done, completed, or finished"
                    
                    return {
                        "reply": reply_message,
                        "current_step": current_step + 1,
                        "total_steps": len(steps),
                        "step_text": step_text,
                        "completed_steps": completed_steps,
                        "status": "viewing_current_step",
                        "session_id": session_id,
                        "procedure_code": procedure.get('code', ''),
                        "procedure_title": procedure.get('title', ''),
                        "requested_step": requested_step,
                        "is_current": True
                    }
                
                else:
                    # Step is not yet reached - show error
                    completed_steps_list = [str(s+1) for s in sorted(completed_steps)] if completed_steps else []
                    if completed_steps_list:
                        completed_text = f"Completed steps: {', '.join(completed_steps_list)}"
                    else:
                        completed_text = "No steps completed yet"
                    
                    error_message = f"Step {requested_step} is not accessible yet. You are currently on Step {current_step + 1}. Please complete the steps in order. {completed_text}."
                    
                    return {
                        "reply": error_message,
                        "current_step": current_step + 1,
                        "total_steps": len(steps),
                        "step_text": steps[current_step] if current_step < len(steps) else None,
                        "completed_steps": completed_steps,
                        "status": "error",
                        "session_id": session_id,
                        "procedure_code": procedure.get('code', ''),
                        "procedure_title": procedure.get('title', ''),
                        "requested_step": requested_step,
                        "error": "step_not_accessible"
                    }
            
            # Check if user wants to go to previous step
            previous_keywords = ['previous', 'prev', 'back', 'previous step', 'go back', 'show previous']
            is_previous = any(keyword in message_lower for keyword in previous_keywords)
            
            if is_previous:
                # User wants to see previous step
                if completed_steps:
                    # Get the last completed step
                    previous_step_index = completed_steps[-1]
                    previous_step_number = previous_step_index + 1
                    previous_step_text = steps[previous_step_index]
                    
                    reply_message = f"Previous Step (Step {previous_step_number} - Completed):\n{previous_step_text}\n\nThis step has been completed."
                    
                    return {
                        "reply": reply_message,
                        "current_step": current_step + 1,
                        "total_steps": len(steps),
                        "step_text": steps[current_step] if current_step < len(steps) else None,
                        "completed_steps": completed_steps,
                        "status": "viewing_previous_step",
                        "session_id": session_id,
                        "procedure_code": procedure.get('code', ''),
                        "procedure_title": procedure.get('title', ''),
                        "previous_step": previous_step_number,
                        "previous_step_text": previous_step_text,
                        "is_completed": True
                    }
                else:
                    # No previous steps completed
                    error_message = "There are no previous steps to view. You haven't completed any steps yet."
                    
                    return {
                        "reply": error_message,
                        "current_step": current_step + 1,
                        "total_steps": len(steps),
                        "step_text": steps[current_step] if current_step < len(steps) else None,
                        "completed_steps": completed_steps,
                        "status": "error",
                        "session_id": session_id,
                        "procedure_code": procedure.get('code', ''),
                        "procedure_title": procedure.get('title', ''),
                        "error": "no_previous_step"
                    }
            
            # Check if user wants to go to next step
            next_keywords = ['next', 'continue', 'proceed']
            next_phrases = ['next step', 'go next', 'move next']
            is_next = (message_lower.strip() in next_keywords) or any(phrase in message_lower for phrase in next_phrases)
            
            # Check if user is confirming completion of current step
            # Only accept exact matches: 'done', 'completed', or 'finished', or 'next'
            confirmation_keywords = ['done', 'completed', 'finished']
            is_confirmation = message_lower.strip() in confirmation_keywords or is_next
            
            # Check if user says step is NOT completed
            not_completed_keywords = ['not done', 'not completed', 'not finished', 'no', 'cannot', 'can\'t', 'unable', 'issue', 'problem', 'error']
            is_not_completed = any(keyword in message_lower for keyword in not_completed_keywords)
            
            if is_not_completed and current_step < len(steps):
                # Step not completed - ask to contact admin
                admin_message = f"I understand that Step {current_step + 1} ({steps[current_step]}) could not be completed. Please contact your administrator for assistance with this issue."
                
                return {
                    "reply": admin_message,
                    "current_step": current_step + 1,
                    "total_steps": len(steps),
                    "step_text": steps[current_step],
                    "completed_steps": completed_steps,
                    "status": "issue_reported",
                    "session_id": session_id,
                    "procedure_code": procedure.get('code', ''),
                    "procedure_title": procedure.get('title', ''),
                    "contact_admin": True
                }
            
            elif is_confirmation and current_step < len(steps):
                # Mark current step as completed
                if current_step not in completed_steps:
                    completed_steps.append(current_step)
                
                # Move to next step
                current_step += 1
                
                if current_step < len(steps):
                    # More steps remaining
                    state['current_step'] = current_step
                    state['completed_steps'] = completed_steps
                    save_conversation_state(session_id, state)
                    
                    # Generate AI response for next step
                    context = f"User completed step {current_step}. Moving to step {current_step + 1}."
                    ai_response = generate_openai_response(
                        message, procedure, current_step, completed_steps, context, is_step_presentation=True
                    )
                    
                    return {
                        "reply": ai_response,
                        "current_step": current_step + 1,
                        "total_steps": len(steps),
                        "step_text": steps[current_step],
                        "completed_steps": completed_steps,
                        "status": "in_progress",
                        "session_id": session_id,
                        "procedure_code": procedure.get('code', ''),
                        "procedure_title": procedure.get('title', '')
                    }
                else:
                    # All steps completed
                    clear_conversation_state(session_id)
                    
                    ai_response = generate_openai_response(
                        "all done", procedure, current_step, completed_steps, "All steps completed", is_step_presentation=False
                    )
                    
                    return {
                        "reply": ai_response,
                        "current_step": len(steps),
                        "total_steps": len(steps),
                        "completed_steps": list(range(len(steps))),
                        "status": "completed",
                        "session_id": session_id,
                        "procedure_code": procedure.get('code', ''),
                        "procedure_title": procedure.get('title', ''),
                        "feedback_requested": True
                    }
            else:
                # User typed something else - remind them to use confirmation keywords
                if current_step < len(steps):
                    reminder_message = f"Please confirm if Step {current_step + 1} ({steps[current_step]}) is completed or not. Respond with: done, completed, or finished"
                    
                    return {
                        "reply": reminder_message,
                        "current_step": current_step + 1,
                        "total_steps": len(steps),
                        "step_text": steps[current_step],
                        "completed_steps": completed_steps,
                        "status": "waiting_confirmation",
                        "session_id": session_id,
                        "procedure_code": procedure.get('code', ''),
                        "procedure_title": procedure.get('title', '')
                    }
                else:
                    # Task completed, might be feedback
                    return {
                        "reply": "Thank you for your feedback! Is there anything else you'd like help with?",
                        "status": "completed",
                        "session_id": session_id,
                        "feedback_received": True
                    }
        
        # New query - search for procedure
        search_query = task_message if task_message else message
        
        # Perform semantic search
        search_results = search_system.search(search_query, top_k=1)
        
        if not search_results:
            return {
                "reply": "I couldn't find a relevant procedure for your query. Please try rephrasing your question.",
                "status": "no_results",
                "session_id": session_id
            }
        
        # Get the best matching procedure
        best_result = search_results[0]
        procedure = best_result['full_procedure']
        steps = procedure.get('steps', [])
        
        if not steps:
            return {
                "reply": "I found a procedure but it doesn't have any steps defined.",
                "status": "error",
                "session_id": session_id
            }
        
        # Initialize new conversation state
        new_state = {
            'procedure': procedure,
            'current_step': 0,
            'completed_steps': [],
            'created_at': time.time(),
            'user_id': user_id
        }
        save_conversation_state(session_id, new_state)
        
        # Generate AI response for first step
        context = f"Starting new procedure: {procedure.get('title')}"
        ai_response = generate_openai_response(
            message, procedure, 0, [], context, is_step_presentation=True
        )
        
        return {
            "reply": ai_response,
            "current_step": 1,
            "total_steps": len(steps),
            "step_text": steps[0],
            "completed_steps": [],
            "status": "started",
            "session_id": session_id,
            "procedure_code": procedure.get('code', ''),
            "procedure_title": procedure.get('title', ''),
            "procedure_description": procedure.get('description', '')
        }

    except Exception as e:
        logger.error(f"Error in chat endpoint: {str(e)}")
        logger.error(traceback.format_exc())
        raise HTTPException(status_code=500, detail=f"Error processing query: {str(e)}")

@app.get("/api/v1/reload_search")
async def reload_search_system():
    """Manually reload the search system from JSON files"""
    try:
        initialize_search_system()
        if search_system is not None:
            return {"status": "success", "message": "Search system reloaded successfully"}
        else:
            return {"status": "error", "message": "Failed to reload search system - no valid JSON files found"}
    except Exception as e:
        logger.error(f"Error reloading search system: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error reloading search system: {str(e)}")

@app.get("/api/v1/search_status")
async def get_search_status():
    """Get the current status of the search system"""
    global search_system
    try:
        if search_system is None:
            return {
                "status": "uninitialized",
                "message": "No search system loaded",
                "procedures_count": 0
            }
        else:
            return {
                "status": "initialized",
                "message": "Search system is ready",
                "procedures_count": len(search_system.data)
            }
    except Exception as e:
        logger.error(f"Error getting search status: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error getting search status: {str(e)}")

@app.post("/api/v1/clear_session")
async def clear_session(session_id: str):
    """Clear a conversation session"""
    try:
        clear_conversation_state(session_id)
        return {"status": "success", "message": f"Session {session_id} cleared"}
    except Exception as e:
        logger.error(f"Error clearing session: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error clearing session: {str(e)}")

@app.get("/api/v1/session_status")
async def get_session_status(session_id: str):
    """Get status of a conversation session"""
    try:
        state = get_conversation_state(session_id)
        if state:
            return {
                "status": "active",
                "session_id": session_id,
                "procedure_title": state.get('procedure', {}).get('title', ''),
                "current_step": state.get('current_step', 0),
                "total_steps": len(state.get('procedure', {}).get('steps', [])),
                "completed_steps": state.get('completed_steps', [])
            }
        else:
            return {
                "status": "inactive",
                "session_id": session_id,
                "message": "No active session found"
            }
    except Exception as e:
        logger.error(f"Error getting session status: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error getting session status: {str(e)}")

if __name__ == "__main__":
    import uvicorn
    host = os.getenv("CHAT_HOST", "0.0.0.0")
    port = int(os.getenv("CHAT_PORT", 8000))
    uvicorn.run(app, host=host, port=port)
