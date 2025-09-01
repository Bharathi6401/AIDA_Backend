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

# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="Chat API Service", version="1.0.0")

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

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

def initialize_search_system():
    """Initialize search system from existing JSON files"""
    global search_system
    try:
        # Look in both current directory and output directory for JSON files
        search_directories = ['.', 'output']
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
            # List files in current directory for debugging
            try:
                current_files = os.listdir('.')
                relevant_files = [f for f in current_files if 'extracted' in f.lower() or f.endswith('.json')]
                logger.info(f"Files in current directory that might be relevant: {relevant_files}")
                
                if os.path.exists('output'):
                    output_files = os.listdir('output')
                    logger.info(f"Files in output directory: {output_files}")
            except Exception as debug_e:
                logger.error(f"Error listing files for debug: {debug_e}")
            
            search_system = None
            
    except Exception as e:
        logger.error(f"Failed to initialize search_system from existing data: {str(e)}")
        logger.error(f"Exception details: {traceback.format_exc()}")
        search_system = None

# Run initialization on startup
initialize_search_system()

class ChatRequest(BaseModel):
    message: str

@app.post("/api/v1/chat/ask")
async def chat(query: ChatRequest):
    global search_system
    try:
        if search_system is None:
            raise HTTPException(status_code=400, detail="No PDF has been uploaded yet. Please upload a PDF first.")
        
        message = query.message.strip()
        if not message:
            raise HTTPException(status_code=400, detail="Query message cannot be empty.")
        
        # Retrieve relevant procedures using semantic search
        results = search_system.search(message, top_k=5)
        
        if not results:
            return {
                "reply": "No relevant procedures found.",
                "results": []
            }
        
        # Format results to match the desired structure
        formatted_results = []
        for result in results:
            procedure = result["full_procedure"]
            formatted_results.append({
                "code": procedure.get("code", ""),
                "title": procedure.get("title", ""),
                "description": procedure.get("description", ""),
                "steps": procedure.get("steps", []),
                "notes": procedure.get("notes", ""),
                "time_interval": procedure.get("time_interval", 0),
                "day_interval": procedure.get("day_interval", 0),
                "score": result.get("cross_encoder_score", result.get("bi_encoder_score", 0.0))
            })
        
        # Construct reply based on the number of results
        reply = f"I found {len(formatted_results)} relevant procedures. Displaying step-by-step:"
        
        return {
            "reply": reply,
            "results": formatted_results
        }

    except Exception as e:
        logger.error(f"Error in chat endpoint: {str(e)}")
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

if __name__ == "__main__":
    import uvicorn
      # Get host and port from environment variables
    host = os.getenv("CHAT_HOST", "0.0.0.0")
    port = int(os.getenv("CHAT_PORT", 8004))
    
    uvicorn.run(app, host=host, port=port)