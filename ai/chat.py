
# chat.py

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
from googletrans import Translator

# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="Multi-Language Chat API Service", version="1.0.0")

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize Google Translator
translator = Translator()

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

# Translation functions
def detect_language(text: str) -> str:
    """Detect the language of input text"""
    try:
        detected = translator.detect(text)
        return detected.lang
    except Exception as e:
        logger.error(f"Language detection failed: {str(e)}")
        return 'en'  # Default to English

def translate_text(text: str, target_lang: str, source_lang: str = 'auto') -> str:
    """Translate text to target language with retry mechanism"""
    try:
        if not text or not text.strip():
            return text
        
        # If target language is English and source is already English, no translation needed
        if target_lang == 'en' and source_lang == 'en':
            return text
        
        # First attempt with specified source language
        try:
            result = translator.translate(text, dest=target_lang, src=source_lang)
            if result and result.text:
                return result.text
        except Exception as e:
            logger.warning(f"First translation attempt failed: {str(e)}")
        
        # Retry with auto-detection
        try:
            result = translator.translate(text, dest=target_lang, src='auto')
            if result and result.text:
                return result.text
        except Exception as e:
            logger.warning(f"Second translation attempt failed: {str(e)}")
            
        # If all attempts fail, return original text
        return text
        
    except Exception as e:
        logger.error(f"Translation failed for text '{text}': {str(e)}")
        return text  # Return original text if translation fails

def translate_with_fallback(text: str, target_lang: str, source_lang: str = 'auto') -> tuple:
    """Translate text with multiple fallback strategies"""
    original_text = text
    translated_text = text
    translation_success = False
    
    try:
        # Strategy 1: Direct translation
        result = translator.translate(text, dest=target_lang, src=source_lang)
        if result and result.text and result.text.strip():
            translated_text = result.text
            translation_success = True
            logger.info(f"Translation successful: '{original_text}' -> '{translated_text}'")
            return translated_text, translation_success
    except Exception as e:
        logger.warning(f"Direct translation failed: {str(e)}")
    
    # Strategy 2: Try with auto-detection
    try:
        result = translator.translate(text, dest=target_lang, src='auto')
        if result and result.text and result.text.strip():
            translated_text = result.text
            translation_success = True
            logger.info(f"Auto-detect translation successful: '{original_text}' -> '{translated_text}'")
            return translated_text, translation_success
    except Exception as e:
        logger.warning(f"Auto-detect translation failed: {str(e)}")
    
    # Strategy 3: Break text into smaller parts for complex queries
    if len(text.split()) > 3:
        try:
            words = text.split()
            translated_words = []
            for word in words:
                try:
                    word_result = translator.translate(word, dest=target_lang, src=source_lang)
                    if word_result and word_result.text:
                        translated_words.append(word_result.text)
                    else:
                        translated_words.append(word)
                except:
                    translated_words.append(word)
            
            if translated_words:
                translated_text = ' '.join(translated_words)
                translation_success = True
                logger.info(f"Word-by-word translation successful: '{original_text}' -> '{translated_text}'")
                return translated_text, translation_success
        except Exception as e:
            logger.warning(f"Word-by-word translation failed: {str(e)}")
    
    logger.error(f"All translation strategies failed for: '{original_text}'")
    return original_text, False

def translate_list(text_list: List[str], target_lang: str, source_lang: str = 'auto') -> List[str]:
    """Translate a list of strings"""
    translated_list = []
    for text in text_list:
        translated_list.append(translate_text(text, target_lang, source_lang))
    return translated_list

def get_language_code(language_name: str) -> str:
    """Convert language name to language code"""
    language_codes = {
        'english': 'en',
        'hindi': 'hi',
        'tamil': 'ta',
        'spanish': 'es',
        'french': 'fr',
        'german': 'de',
        'italian': 'it',
        'portuguese': 'pt',
        'russian': 'ru',
        'chinese': 'zh',
        'japanese': 'ja',
        'korean': 'ko',
        'arabic': 'ar',
        'bengali': 'bn',
        'gujarati': 'gu',
        'kannada': 'kn',
        'malayalam': 'ml',
        'marathi': 'mr',
        'punjabi': 'pa',
        'telugu': 'te',
        'urdu': 'ur'
    }
    
    return language_codes.get(language_name.lower(), 'en')

def get_language_name(language_code: str) -> str:
    """Convert language code to language name"""
    code_to_language = {
        'en': 'English',
        'hi': 'Hindi',
        'ta': 'Tamil',
        'es': 'Spanish',
        'fr': 'French',
        'de': 'German',
        'it': 'Italian',
        'pt': 'Portuguese',
        'ru': 'Russian',
        'zh': 'Chinese',
        'ja': 'Japanese',
        'ko': 'Korean',
        'ar': 'Arabic',
        'bn': 'Bengali',
        'gu': 'Gujarati',
        'kn': 'Kannada',
        'ml': 'Malayalam',
        'mr': 'Marathi',
        'pa': 'Punjabi',
        'te': 'Telugu',
        'ur': 'Urdu'
    }
    
    return code_to_language.get(language_code, 'English')

# Run initialization on startup
initialize_search_system()


# class ChatRequest(BaseModel):
#     message: str
#     user_id: int = 3
#     task_message: str = "Check the Engine Oil Level"

# Updated ChatRequest model - message is required, user_id and task_message are optional
class ChatRequest(BaseModel):
    message: str
    user_id: Optional[int] = None
    task_message: Optional[str] = None


@app.post("/v1/chat/ask")
async def chat(query: ChatRequest):
    global search_system
    try:
        if search_system is None:
            # Try to lazily initialize from any available JSON files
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
        
        message = query.message.strip()
        user_id = query.user_id
        task_message = query.task_message.strip() if query.task_message else None
        
        if not message:
            raise HTTPException(status_code=400, detail="Query message cannot be empty.")
        
        # Step 1: Auto-detect the language from the message
        detected_lang_code = detect_language(message)
        logger.info(f"Detected language code: {detected_lang_code}")
        
        # Get the language name from detected code, default to English if not found
        detected_language = get_language_name(detected_lang_code)
        target_lang_code = detected_lang_code
        
        logger.info(f"Auto-detected language: {detected_language} (code: {target_lang_code})")
        logger.info(f"Original message: {message}")
        logger.info(f"User ID: {user_id}, Task Message: {task_message}")
        
        # Step 2: Translate the incoming query to English if it's not already English
        english_query = message
        translation_success = True
        
        if target_lang_code != 'en':
            english_query, translation_success = translate_with_fallback(message, 'en', target_lang_code)
            logger.info(f"Translated query to English: {english_query} (Success: {translation_success})")
        
        # Handle task_message restriction (for now, apply if task_message is provided and user_id == 1; extend for other users as needed)
        if task_message:
            # Translate task_message to English
            task_english = task_message
            if target_lang_code != 'en':
                task_english, task_translation_success = translate_with_fallback(task_message, 'en', target_lang_code)
                logger.info(f"Translated task_message to English: {task_english} (Success: {task_translation_success})")
            else:
                task_english = task_message
            
            # Search for task-relevant procedures (use higher top_k to capture more)
            task_results = search_system.search(task_english, top_k=10)
            task_titles = {result["title"] for result in task_results}
            task_codes = {result["full_procedure"].get("code", "") for result in task_results}
            logger.info(f"Task-relevant titles: {task_titles}, codes: {task_codes}")
            
            # Create multiple search variations for the query
            search_queries = [english_query]
            
            # Add keyword-based fallbacks for common terms
            oil_keywords = {
                'tamil': ['எண்ணெய்', 'மாற்று', 'மாற்றுவது'],
                'hindi': ['तेल', 'बदल', 'बदलना', 'बदलें'],
                'english': ['oil', 'change', 'replace']
            }
            
            # If translation failed or we suspect it's an oil-related query, add fallbacks
            if not translation_success or any(keyword in message.lower() for lang_keywords in oil_keywords.values() for keyword in lang_keywords):
                search_queries.extend([
                    "change oil",
                    "oil change",
                    "engine oil",
                    "check oil level",
                    "oil maintenance"
                ])
            
            # Perform semantic search using multiple query variations
            all_results = []
            for q in search_queries:
                try:
                    query_results = search_system.search(q, top_k=5)
                    all_results.extend(query_results)
                except Exception as e:
                    logger.warning(f"Search failed for query '{q}': {str(e)}")
            
            # Remove duplicates based on procedure code and title
            seen = set()
            unique_results = []
            for result in all_results:
                key = (result["full_procedure"].get("code", ""), result["full_procedure"].get("title", ""))
                if key not in seen:
                    seen.add(key)
                    unique_results.append(result)
            
            # Filter to only task-relevant procedures
            filtered_results = []
            for result in unique_results:
                proc_title = result["title"]
                proc_code = result["full_procedure"].get("code", "")
                if proc_title in task_titles or proc_code in task_codes:
                    filtered_results.append(result)
            
            # Sort by score and take top 5
            if filtered_results:
                filtered_results.sort(key=lambda x: x.get("cross_encoder_score", x.get("bi_encoder_score", 0.0)), reverse=True)
                results = filtered_results[:5]
            else:
                results = []
                no_access_message = "You don't have access to this part."
                if target_lang_code != 'en':
                    no_access_message = translate_text(no_access_message, target_lang_code, 'en')
                return {
                    "reply": no_access_message,
                    "results": [],
                    "language": detected_language,
                    "detected_language_code": target_lang_code,
                    "original_query": message,
                    "english_query": english_query if target_lang_code != 'en' else None,
                    "user_id": user_id,
                    "task_message": task_message
                }
        else:
            # Full access if no task_message
            # Create multiple search variations for better results
            search_queries = [english_query]
            
            # Add keyword-based fallbacks for common terms
            oil_keywords = {
                'tamil': ['எண்ணெய்', 'மாற்று', 'மாற்றுவது'],
                'hindi': ['तेल', 'बदल', 'बदलना', 'बदलें'],
                'english': ['oil', 'change', 'replace']
            }
            
            # If translation failed or we suspect it's an oil-related query, add fallbacks
            if not translation_success or any(keyword in message.lower() for lang_keywords in oil_keywords.values() for keyword in lang_keywords):
                search_queries.extend([
                    "change oil",
                    "oil change",
                    "engine oil",
                    "check oil level",
                    "oil maintenance"
                ])
            
            # Step 4: Perform semantic search using multiple query variations
            all_results = []
            for query in search_queries:
                try:
                    query_results = search_system.search(query, top_k=5)
                    all_results.extend(query_results)
                except Exception as e:
                    logger.warning(f"Search failed for query '{query}': {str(e)}")
            
            # Remove duplicates based on procedure code and title
            seen = set()
            unique_results = []
            for result in all_results:
                key = (result["full_procedure"].get("code", ""), result["full_procedure"].get("title", ""))
                if key not in seen:
                    seen.add(key)
                    unique_results.append(result)
            
            # Sort by score and take top 5
            if unique_results:
                unique_results.sort(key=lambda x: x.get("cross_encoder_score", x.get("bi_encoder_score", 0.0)), reverse=True)
                results = unique_results[:5]
            else:
                results = []
        
        if not results:
            no_results_message = "No relevant procedures found."
            if target_lang_code != 'en':
                no_results_message = translate_text(no_results_message, target_lang_code, 'en')
            
            return {
                "reply": no_results_message,
                "results": [],
                "language": detected_language,  # Return auto-detected language
                "detected_language_code": target_lang_code,
                "original_query": message,
                "english_query": english_query if target_lang_code != 'en' else None,
                "user_id": user_id,
                "task_message": task_message
            }
        
        # Step 5: Format and translate results to target language
        formatted_results = []
        for result in results:
            procedure = result["full_procedure"]
            
            # Get original English content
            original_title = procedure.get("title", "")
            original_description = procedure.get("description", "")
            original_steps = procedure.get("steps", [])
            original_notes = procedure.get("notes", "")
            
            # Translate content if target language is not English
            if target_lang_code != 'en':
                translated_title = translate_text(original_title, target_lang_code, 'en')
                translated_description = translate_text(original_description, target_lang_code, 'en')
                translated_steps = translate_list(original_steps, target_lang_code, 'en')
                translated_notes = translate_text(original_notes, target_lang_code, 'en')
            else:
                translated_title = original_title
                translated_description = original_description
                translated_steps = original_steps
                translated_notes = original_notes
            
            formatted_results.append({
                "code": procedure.get("code", ""),
                "title": translated_title,
                "description": translated_description,
                "steps": translated_steps,
                "notes": translated_notes,
                "time_interval": procedure.get("time_interval", 0),
                "day_interval": procedure.get("day_interval", 0),
                "score": result.get("cross_encoder_score", result.get("bi_encoder_score", 0.0))
            })
        
        # Step 6: Create reply message in target language
        reply_message = f"I found {len(formatted_results)} relevant procedures. Displaying step-by-step:"
        if target_lang_code != 'en':
            reply_message = translate_text(reply_message, target_lang_code, 'en')
        
        logger.info(f"Final reply in {detected_language}: {reply_message}")
        
        return {
            "reply": reply_message,
            "results": formatted_results,
            "language": detected_language,  # Return auto-detected language name
            "detected_language_code": target_lang_code,  # Return auto-detected language code
            "original_query": message,
            "english_query": english_query if target_lang_code != 'en' else None,
            "user_id": user_id,
            "task_message": task_message
        }

    except Exception as e:
        logger.error(f"Error in chat endpoint: {str(e)}")
        error_message = f"Error processing query: {str(e)}"
        
        # Try to translate error message to target language
        try:
            if 'target_lang_code' in locals() and target_lang_code != 'en':
                error_message = translate_text(error_message, target_lang_code, 'en')
        except:
            pass  # If translation fails, use English error message
            
        raise HTTPException(status_code=500, detail=error_message)

@app.get("/api/v1/supported_languages")
async def get_supported_languages():
    """Get list of supported languages"""
    languages = {
        "English": "en",
        "Hindi": "hi", 
        "Tamil": "ta",
        "Spanish": "es",
        "French": "fr",
        "German": "de",
        "Italian": "it",
        "Portuguese": "pt",
        "Russian": "ru",
        "Chinese": "zh",
        "Japanese": "ja",
        "Korean": "ko",
        "Arabic": "ar",
        "Bengali": "bn",
        "Gujarati": "gu",
        "Kannada": "kn",
        "Malayalam": "ml",
        "Marathi": "mr",
        "Punjabi": "pa",
        "Telugu": "te",
        "Urdu": "ur"
    }
    
    return {
        "supported_languages": languages,
        "total_count": len(languages)
    }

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

@app.get("/api/v1/detect_language")
async def detect_text_language(text: str):
    """Detect language of given text"""
    try:
        detected_lang_code = detect_language(text)
        detected_language = get_language_name(detected_lang_code)
        
        return {
            "text": text,
            "detected_language": detected_language,
            "detected_language_code": detected_lang_code
        }
    except Exception as e:
        logger.error(f"Error detecting language: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error detecting language: {str(e)}")

if __name__ == "__main__":
    import uvicorn
    # Get host and port from environment variables

    host = os.getenv("CHAT_HOST", "0.0.0.0")
    port = int(os.getenv("CHAT_PORT", 8000))
    uvicorn.run(app, host=host, port=port)



    # host = os.getenv("CHAT_HOST", "0.0.0.0")
    # port = int(os.getenv("CHAT_PORT", 8004))
    
    # uvicorn.run(app, host=host, port=port)