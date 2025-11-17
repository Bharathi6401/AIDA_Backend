# main.py - OPTIMIZED FOR FULL GPU USAGE

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
import logging
import time
import json
import os
from pathlib import Path
import threading
from datetime import datetime
import hashlib
import re
import subprocess
from llama_cpp import Llama
import fitz  # PyMuPDF
import psycopg2
from psycopg2.extras import execute_values
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from typing import List, Dict, Optional
import multiprocessing as mp

# Get optimal CPU count
CPU_CORES = mp.cpu_count()

# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Configuration via environment variables
MEDIA_ROOT = os.getenv("MEDIA_ROOT", r"/home/uploads")

app = FastAPI(title="PDF Extraction Service", version="1.0.0")

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

DB_CONFIG = {
    "dbname": os.getenv("DB_NAME", "postgres"),
    "user": os.getenv("DB_USER", "postgres"),
    "password": os.getenv("DB_PASSWORD", "SkyrichGanapathy@13"),
    "host": os.getenv("DB_HOST", "postgres"),
    "port": os.getenv("DB_PORT", "5432"),
}

# --- Background extraction state ---
_extraction_lock = threading.Lock()
_extraction_thread: Optional[threading.Thread] = None
_extraction_running: bool = False
_extraction_last_started_at: Optional[str] = None
_extraction_last_finished_at: Optional[str] = None
_extraction_last_result: Dict = {}
_extraction_last_error: Optional[str] = None

EMAIL_HOST = os.getenv("EMAIL_HOST", "smtp.gmail.com")
EMAIL_PORT = int(os.getenv("EMAIL_PORT", "587"))
EMAIL_USE_TLS = os.getenv("EMAIL_USE_TLS", "true").lower() == "true"
EMAIL_HOST_USER = os.getenv("EMAIL_HOST_USER", "")
EMAIL_HOST_PASSWORD = os.getenv("EMAIL_HOST_PASSWORD", "")
DEFAULT_FROM_EMAIL = os.getenv("DEFAULT_FROM_EMAIL", EMAIL_HOST_USER)

# ============= GPU MONITORING FUNCTION =============
def get_gpu_usage():
    """Check NVIDIA GPU usage in real-time"""
    try:
        result = subprocess.run(
            ['nvidia-smi', '--query-gpu=index,name,memory.used,memory.total,utilization.gpu,temperature.gpu',
             '--format=csv,noheader,nounits'],
            capture_output=True,
            text=True,
            timeout=5
        )
        if result.returncode == 0:
            lines = result.stdout.strip().split('\n')
            for line in lines:
                idx, name, mem_used, mem_total, gpu_util, temp = line.split(', ')
                logger.info(f"🎮 GPU {idx}: {name} | VRAM: {mem_used}/{mem_total}MB ({int(mem_used)/int(mem_total)*100:.1f}%) | Util: {gpu_util}% | Temp: {temp}°C")
                return {
                    "gpu_index": idx,
                    "gpu_name": name,
                    "vram_used_mb": int(mem_used),
                    "vram_total_mb": int(mem_total),
                    "gpu_utilization": int(gpu_util),
                    "temperature": int(temp)
                }
        else:
            logger.warning("⚠️ nvidia-smi not available")
            return None
    except Exception as e:
        logger.error(f"⚠️ GPU monitoring error: {e}")
        return None

# ============= OPTIMIZED CONFIG FOR FULL GPU USAGE =============
CONFIG = {
    # ============= MODEL PATHS =============
    "model_path": os.getenv("LLM_MODEL_PATH", "/models/Phi-3-mini-4k-instruct-q4.gguf"),
    "output_json": os.getenv("OUTPUT_JSON", "extracted_procedures_final.json"),
    
    # ============= LLAMA.CPP PARAMETERS (VALID ONLY) =============
    "n_ctx": int(os.getenv("LLM_CONTEXT", "4096")),           # Max context
    "n_gpu_layers": -1,                                        # -1 = ALL layers on GPU
    "n_batch": int(os.getenv("LLM_BATCH_SIZE", "2048")),      # DOUBLED for speed
    "n_threads": int(os.getenv("LLM_THREADS", "8")),          # CPU threads
    "n_threads_batch": int(os.getenv("LLM_THREADS_BATCH", "8")),  # Batch threads
    "f16_kv": True,                                            # Float16 cache
    "use_mlock": True,                                         # Lock in RAM
    "use_mmap": True,                                          # Memory-map file
    "verbose": False,                                          # Disable for speed
    "seed": 42,                                                # Reproducibility
    
    # ============= APPLICATION SETTINGS =============
    "max_workers": int(os.getenv("MAX_WORKERS", "4")),        # Reduced - GPU is bottleneck
    "chunk_size": int(os.getenv("CHUNK_SIZE", "4000")),
    "chunk_overlap": int(os.getenv("CHUNK_OVERLAP", "150")),
    "chunk_batch_size": int(os.getenv("CHUNK_BATCH", "1")),   # Process 1 at a time
    "max_retries": int(os.getenv("MAX_RETRIES", "2")),
    "timeout_seconds": int(os.getenv("TIMEOUT", "300")),
    "debug_mode": os.getenv("DEBUG_MODE", "false").lower() == "true",
    "start_page": None,
    "end_page": None,
}

# Define PROMPT_TEMPLATE
PROMPT_TEMPLATE = """Extract maintenance procedure details from this text and output valid JSON with time interval calculations:

PROCEDURE CONTEXT:
Page Number: {page_number}
Procedure Code: {procedure_code}

MAINTENANCE SCHEDULE REFERENCE:
Code | Frequency
-----|----------
A    | Daily or every 8 hours
B    | Quarterly or every 250 hours
C    | Six months or every 500 hours
D    | Annual or every 1000 hours
E    | Two years or every 2000 hours

PROCEDURE TEXT:
{procedure_text}

OUTPUT FORMAT:
{{
    "procedures": [
        {{
            "code": "A-17",
            "title": "Replace the Fuel Filters - Ford Models",
            "description": "Replacing the gasoline fuel filter...",
            "steps": [
                "Locate the fuel system components mounted undernee the engine pivot plate (viewed from bottom of engine pivot plate).",
                "At the pre-filter, disconnect and plug the fuel hose that goes to the fuel tank.",
                "Disconnect the fuel hose from the fuel pre-filter to the fuel pump, then remove the pre-filter.",
                "Install the new fuel pre-filter (Genie part number 52179) and connect the fuel hoses to the filter.",
                "Clean up any fuel that may have spilled during the installation procedure."
            ],
            "notes": "Perform this procedure with the engine off...",
            "time_interval": 250,
            "day_interval": 90,
            "month_interval": 3,
            "schedule_category": "Quarterly"
        }}
    ]
}}

CALCULATION RULES:
1. For procedure code A: 8 hours, 1 day, 0 months
2. For procedure code B: 250 hours, 90 days, 3 months
3. For procedure code C: 500 hours, 180 days, 6 months
4. For procedure code D: 1000 hours, 365 days, 12 months
5. For procedure code E: 2000 hours, 730 days, 24 months

OUTPUT MUST:
1. Include ALL steps exactly as they appear in the text
2. Preserve all safety warnings and notes verbatim
3. Use the exact procedure code provided
4. Calculate time_intervals according to the calculation rules
5. Ensure 'title' is a non-empty string describing the procedure (if no title is found, generate a title based on the procedure code and first sentence of the text)
6. Ensure 'description' is a non-empty string summarizing the procedure
7. Ensure 'steps' is a non-empty list of strings
8. Never invent steps or information not present in the text"""

class ProcedureExtractor:
    def __init__(self, config: Dict):
        self.config = config
        self.debug_dir = os.path.join(os.path.dirname(config["output_json"]), "debug_logs")
        os.makedirs(self.debug_dir, exist_ok=True)
        self.llm = self._initialize_llm()
        self.cache_file = f"{self.config['output_json']}.cache"
        self.cache = self._load_cache()
        
    def log_debug(self, message: str):
        logger.debug(message)
    
    def _load_cache(self) -> Dict:
        """Load processed chunks from cache"""
        try:
            if os.path.exists(self.cache_file):
                with open(self.cache_file, "r") as f:
                    return json.load(f)
        except (json.JSONDecodeError, Exception) as e:
            self._log_debug("cache_load_error.txt", f"Cache loading failed: {str(e)}")
        return {}
    
    def _save_cache(self):
        """Save processed chunks to cache"""
        try:
            with open(self.cache_file, "w") as f:
                json.dump(self.cache, f)
        except Exception as e:
            self._log_debug("cache_save_error.txt", f"Cache saving failed: {str(e)}")
    
    def _log_debug(self, filename: str, content: str):
        """Save debug information to file"""
        path = os.path.join(self.debug_dir, filename)
        with open(path, "a", encoding="utf-8") as f:
            f.write(content + "\n")
    
    def _initialize_llm(self):
        """Initialize the local LLM with optimized settings and GPU monitoring"""
        try:
            logger.info("=" * 60)
            logger.info("🚀 INITIALIZING PHI-3 MODEL WITH FULL GPU")
            logger.info("=" * 60)
            logger.info("📊 GPU Status BEFORE Loading Model:")
            get_gpu_usage()
            
            # Extract ONLY valid Llama() parameters
            llama_params = {
                "model_path": self.config["model_path"],
                "n_ctx": self.config["n_ctx"],
                "n_gpu_layers": self.config["n_gpu_layers"],
                "n_batch": self.config["n_batch"],
                "n_threads": self.config["n_threads"],
                "n_threads_batch": self.config["n_threads_batch"],
                "f16_kv": self.config["f16_kv"],
                "use_mlock": self.config["use_mlock"],
                "use_mmap": self.config["use_mmap"],
                "verbose": self.config["verbose"],
                "seed": self.config["seed"],
            }
            
            logger.info("⏳ Loading model to GPU...")
            llm = Llama(**llama_params)
            
            logger.info("✅ Model loaded successfully!")
            logger.info("📊 GPU Status AFTER Loading Model:")
            gpu_info = get_gpu_usage()
            
            # Validate GPU usage
            if gpu_info and gpu_info["vram_used_mb"] < 2000:
                logger.warning("⚠️ WARNING: Low VRAM usage detected! Model may not be on GPU!")
                logger.warning(f"⚠️ Expected VRAM: 4-6 GB, Got: {gpu_info['vram_used_mb']/1024:.1f} GB")
                logger.warning("⚠️ Reinstall llama-cpp-python with CUDA support:")
                logger.warning("⚠️ CMAKE_ARGS=\"-DGGML_CUDA=on\" pip install llama-cpp-python --force-reinstall --no-cache-dir")
            else:
                logger.info(f"✅ GPU is being used! VRAM: {gpu_info['vram_used_mb']/1024:.1f} GB")
            
            return llm
            
        except Exception as e:
            logger.error(f"❌ LLM initialization failed: {str(e)}")
            self._log_debug("llm_init_error.txt", f"LLM initialization failed: {str(e)}")
            raise
    
    def _clean_llm_output(self, output: str, procedure_code: str, procedure_text: str) -> Dict:
        """Try multiple strategies to ensure valid JSON is extracted from LLM output."""
        try:
            # Try direct JSON
            try:
                result = json.loads(output)
                if "procedures" in result:
                    valid_procedures = []
                    for proc in result.get("procedures", []):
                        if not proc.get("title") or not isinstance(proc["title"], str) or not proc["title"].strip():
                            first_sentence = procedure_text.split('.')[0].strip()[:50]
                            proc["title"] = f"{procedure_code}: {first_sentence or 'Untitled Procedure'}"
                            self._log_debug("invalid_procedure.txt", f"Generated fallback title for {procedure_code}: {proc['title']}")
                        if not proc.get("description") or not isinstance(proc["description"], str) or not proc["description"].strip():
                            proc["description"] = proc["title"]
                            self._log_debug("invalid_procedure.txt", f"Set description to title for {procedure_code}: {proc['description']}")
                        if not proc.get("steps") or not isinstance(proc["steps"], list) or len(proc["steps"]) == 0:
                            proc["steps"] = [procedure_text.split('\n')[0].strip() or "No steps provided"]
                            self._log_debug("invalid_procedure.txt", f"Set default steps for {procedure_code}: {proc['steps']}")
                        valid_procedures.append(proc)
                    result["procedures"] = valid_procedures
                    return result
            except:
                pass

            # Try to extract using helper
            json_str = self._extract_json_from_output(output)
            if json_str:
                repaired = self._repair_json(json_str)
                try:
                    result = json.loads(repaired)
                    if "procedures" in result:
                        valid_procedures = []
                        for proc in result.get("procedures", []):
                            if not proc.get("title") or not isinstance(proc["title"], str) or not proc["title"].strip():
                                first_sentence = procedure_text.split('.')[0].strip()[:50]
                                proc["title"] = f"{procedure_code}: {first_sentence or 'Untitled Procedure'}"
                                self._log_debug("invalid_procedure.txt", f"Generated fallback title for {procedure_code}: {proc['title']}")
                            if not proc.get("description") or not isinstance(proc["description"], str) or not proc["description"].strip():
                                proc["description"] = proc["title"]
                                self._log_debug("invalid_procedure.txt", f"Set description to title for {procedure_code}: {proc['description']}")
                            if not proc.get("steps") or not isinstance(proc["steps"], list) or len(proc["steps"]) == 0:
                                proc["steps"] = [procedure_text.split('\n')[0].strip() or "No steps provided"]
                                self._log_debug("invalid_procedure.txt", f"Set default steps for {procedure_code}: {proc['steps']}")
                            valid_procedures.append(proc)
                        result["procedures"] = valid_procedures
                        return result
                except json.JSONDecodeError as e:
                    self._log_debug("json_decode_error.txt", f"Error: {e}\nString: {repaired[:500]}")
            
            logger.warning("Could not extract valid JSON after attempts.")
            self._log_debug("llm_failed_output.txt", output)
            return {"procedures": []}

        except Exception as e:
            logger.error(f"Error in _clean_llm_output: {e}")
            self._log_debug("clean_llm_output_exception.txt", f"{str(e)}\nOutput: {output[:500]}")
            return {"procedures": []}

    def _extract_json_from_output(self, output: str) -> Optional[str]:
        """Extract JSON portion from markdown or code block"""
        code_block_match = re.search(r'```(?:json)?\n(.*?)\n```', output, re.DOTALL)
        if code_block_match:
            return code_block_match.group(1)
        brace_match = re.search(r'\{.*\}', output, re.DOTALL)
        if brace_match:
            return brace_match.group(0)
        return None
    
    def _repair_json(self, json_str: str) -> str:
        """Attempt to fix common JSON formatting issues"""
        json_str = re.sub(r',\s*([}\]])', r'\1', json_str)
        json_str = json_str.replace("'", '"')
        json_str = re.sub(r'([{,]\s*)([a-zA-Z_][a-zA-Z0-9_]*)\s*:', r'\1"\2":', json_str)
        return json_str
    
    def extract_with_llm(self, prompt: str, procedure_code: str, procedure_text: str) -> Optional[Dict]:
        """Process text chunk with enhanced validation and GPU monitoring"""
        chunk_hash = hashlib.md5(prompt.encode()).hexdigest()
        
        if chunk_hash in self.cache:
            logger.info(f"✅ Cache hit for procedure {procedure_code}")
            return self.cache[chunk_hash]
        
        logger.info(f"🔄 Processing procedure {procedure_code}...")
        start_time = time.time()
        
        for attempt in range(self.config["max_retries"]):
            try:
                output = self.llm.create_chat_completion(
                    messages=[{"role": "user", "content": prompt}],
                    response_format={"type": "json_object"},
                    temperature=0.0,
                    max_tokens=1000
                )
                
                result = output['choices'][0]['message']['content']
                
                if self.config["debug_mode"]:
                    self._log_debug(f"llm_output_attempt{attempt}.txt", result)
                
                parsed = self._clean_llm_output(result, procedure_code, procedure_text)
                
                if not isinstance(parsed, dict):
                    raise ValueError("Output is not a dictionary")
                if "procedures" not in parsed:
                    raise ValueError("Missing 'procedures' key")
                if not isinstance(parsed["procedures"], list):
                    raise ValueError("'procedures' must be a list")
                
                self.cache[chunk_hash] = parsed
                self._save_cache()
                
                elapsed = time.time() - start_time
                logger.info(f"✅ Processed {procedure_code} in {elapsed:.2f}s")
                
                # Monitor GPU after inference
                gpu_info = get_gpu_usage()
                if gpu_info:
                    logger.info(f"📊 GPU Utilization: {gpu_info['gpu_utilization']}% | VRAM: {gpu_info['vram_used_mb']}MB")
                
                return parsed
                
            except Exception as e:
                self._log_debug(f"error_attempt{attempt}.txt", f"Error: {str(e)}\nOutput: {result[:500] if 'result' in locals() else 'N/A'}")
                logger.warning(f"⚠️ Attempt {attempt + 1}/{self.config['max_retries']} failed: {str(e)}")
                if attempt == self.config["max_retries"] - 1:
                    self._log_debug("final_failed_output.txt", result if 'result' in locals() else "No output generated")
                time.sleep(1)
        
        return {"procedures": []}
    
    def _post_process_procedures(self, procedures: List[Dict]) -> List[Dict]:
        """Clean and merge procedure fragments"""
        merged = []
        current = None
        
        for proc in procedures:
            if current:
                if len(current["content"]) < 100 or "continued" in current["content"].lower():
                    current["content"] += "\n" + proc["content"]
                    current["merged"] = True
                    continue
                else:
                    merged.append(current)
            current = proc
        
        if current:
            merged.append(current)
        
        return merged
    
    def _split_by_procedures(self, text: str, page_num: int) -> List[Dict]:
        """Split page content into individual procedures using multiple detection methods"""
        procedures = []
        current_procedure = None
        
        pattern_matchers = [
            r'^\s*([A-Z]-\d+)\s*$',
            r'^\s*(?:Procedure|Step)\s*([A-Z]?\d+)\s*:',
            r'^\s*Section\s+([A-Z]\d+)\s*$',
            r'^\s*Task\s+([A-Z]-\d+\.\d+)\s*',
            r'^\s*\d+\.\d+\.\d+\s*',
            r'^\s*[A-Z]{2,}-\d+\s*$',
            r'^\s*\[([A-Z]+-\d+)\]\s*'
        ]
        
        for line in text.split('\n'):
            line = line.strip()
            if not line:
                continue
                
            matched_code = None
            for pattern in pattern_matchers:
                match = re.match(pattern, line)
                if match:
                    matched_code = match.group(1) if match.lastindex else match.group(0)
                    break
                    
            is_procedure_heading = (
                matched_code and
                len(line.split()) < 5 and
                not line.endswith('.') and
                not line[0].islower()
            )
            
            if is_procedure_heading:
                if current_procedure:
                    procedures.append(current_procedure)
                current_procedure = {
                    "code": matched_code.strip(),
                    "page": page_num,
                    "content": line + "\n",
                    "detected_by": pattern
                }
            elif current_procedure:
                current_procedure["content"] += line + "\n"
        
        if current_procedure:
            procedures.append(current_procedure)
        
        return self._post_process_procedures(procedures)

    def extract_from_pdf(self, pdf_path: str) -> List[Dict]:
        """Main pipeline: Extract text from PDF and process procedures by page - DYNAMIC PAGE RANGE"""
        logger.info(f"Extracting text from: {pdf_path}")

        try:
            doc = fitz.open(pdf_path)
            total_pages = len(doc)
            
            # DYNAMIC PAGE RANGE - Process entire PDF
            start_page = 0  # First page (0-indexed)
            end_page = total_pages - 1  # Last page (0-indexed)
            
            # Update config with dynamic values
            self.config['start_page'] = start_page + 1  # Store as 1-indexed for logging
            self.config['end_page'] = end_page + 1      # Store as 1-indexed for logging
            
            logger.info(f"PDF has {total_pages} pages")
            logger.info(f"Processing ALL pages: {start_page+1}-{end_page+1}")
            
            all_procedures = []
            
            for page_num in range(start_page, end_page + 1):
                page = doc.load_page(page_num)
                text = page.get_text("text").strip()
                
                if not text:
                    logger.warning(f"Page {page_num+1}: No text found")
                    continue
                
                if self.config["debug_mode"]:
                    self._log_debug(f"page{page_num+1}_raw.txt", text)
                
                procedures = self._split_by_procedures(text, page_num + 1)
                
                if not procedures:
                    logger.info(f"Page {page_num+1}: No procedure codes found")
                    continue
                
                logger.info(f"Page {page_num+1}: Found {len(procedures)} procedure codes")
                
                for proc in procedures:
                    prompt = PROMPT_TEMPLATE.format(
                        page_number=proc["page"],
                        procedure_code=proc["code"],
                        procedure_text=proc["content"]
                    )
                    
                    result = self.extract_with_llm(prompt, proc["code"], proc["content"])
                    if result and result.get("procedures"):
                        all_procedures.extend(result["procedures"])
                        logger.info(f"Extracted procedure {proc['code']} from page {proc['page']}")
                    else:
                        logger.warning(f"Failed to extract procedure {proc['code']} from page {proc['page']}")
            
            logger.info(f"TOTAL EXTRACTED: {len(all_procedures)} procedures from {total_pages} pages")
            return all_procedures
            
        except Exception as e:
            logger.error(f"Failed to extract text from PDF: {str(e)}")
            self._log_debug("pdf_extraction_error.txt", f"Error: {str(e)}")
            return []

    def save_results(self, procedures: List[Dict], output_path: str):
        """Save extracted procedures to JSON file with atomic write"""
        temp_file = f"{output_path}.tmp"
        
        try:
            with open(temp_file, "w", encoding="utf-8") as f:
                json.dump({"procedures": procedures}, f, indent=2, ensure_ascii=False)
            
            os.replace(temp_file, output_path)
            logger.info(f"Saved {len(procedures)} procedures to {output_path}")
        
        except Exception as e:
            if os.path.exists(temp_file):
                os.remove(temp_file)
            logger.error(f"Failed to save results: {str(e)}")
            self._log_debug("save_results_error.txt", f"Error: {str(e)}")
            raise

def insert_procedures_to_db(json_path: str):
    with open(json_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    procedures = data["procedures"]

    conn = psycopg2.connect(
        dbname=os.getenv("DB_NAME", DB_CONFIG["dbname"]),
        user=os.getenv("DB_USER", DB_CONFIG["user"]),
        password=os.getenv("DB_PASSWORD", DB_CONFIG["password"]),
        host=os.getenv("DB_HOST", DB_CONFIG["host"]),
        port=os.getenv("DB_PORT", DB_CONFIG["port"]),
    )
    cur = conn.cursor()

    for proc in procedures:
        machine_id = proc.get("machine_id", "unknown")
        code = proc.get("code")
        description = proc.get("title") or proc.get("description", "")
        schedule_category = proc.get("schedule_category", "Unknown")

        def extract_first(value):
            if isinstance(value, list):
                return value[0] if value else 0
            return value if isinstance(value, (int, float)) else 0

        intervals = proc.get("time_intervals", {})
        time_interval = extract_first(intervals.get("hours"))
        day_interval = extract_first(intervals.get("days"))
        month_interval = extract_first(intervals.get("months"))

        # Check for duplicates based on description + machine_id
        cur.execute("""
            SELECT procedure_id FROM maintenance_procedures
            WHERE description = %s AND machine_id = %s
        """, (description, machine_id))
        existing = cur.fetchone()
        if existing:
            print(f"⚠ Skipping duplicate: {description} for machine {machine_id}")
            continue

        # Insert with machine_id
        cur.execute("""
            INSERT INTO maintenance_procedures
            (description, schedule_category, time_interval, day_interval, month_interval, machine_id)
            VALUES (%s, %s, %s, %s, %s, %s)
            RETURNING procedure_id
        """, (
            description,
            schedule_category,
            time_interval,
            day_interval,
            month_interval,
            machine_id
        ))

        procedure_id = cur.fetchone()[0]

        step_values = [
            (procedure_id, idx + 1, step)
            for idx, step in enumerate(proc.get("steps", []))
            if step
        ]

        if step_values:
            execute_values(cur, """
                INSERT INTO procedure_steps (procedure_id, step_no, step_description)
                VALUES %s
            """, step_values)

    conn.commit()
    cur.close()
    conn.close()
    print(f"✅ Inserted {len(procedures)} procedures with machine IDs into the DB.")
    
def send_extraction_email(contact_email: str, asset_id: int):
    """Send email notification after extraction."""
    try:
        subject = f"Extraction Completed for Asset ID {asset_id}"
        body = f"""
        Hello,

        Your file with Asset ID {asset_id} has been successfully processed and extracted.

        Regards,
        Extraction Service
        """

        msg = MIMEMultipart()
        msg["From"] = DEFAULT_FROM_EMAIL
        msg["To"] = contact_email
        msg["Subject"] = subject
        msg.attach(MIMEText(body, "plain"))

        with smtplib.SMTP(EMAIL_HOST, EMAIL_PORT) as server:
            if EMAIL_USE_TLS:
                server.starttls()
            server.login(EMAIL_HOST_USER, EMAIL_HOST_PASSWORD)
            server.send_message(msg)

        logger.info(f"Notification email sent to {contact_email} for asset_id {asset_id}")

    except Exception as e:
        logger.error(f"Failed to send email to {contact_email} for asset_id {asset_id}: {e}")

def update_file_manager_status(asset_id: int, status: int = 1, contact_email: Optional[str] = None):
    """Update extraction status in file_manager table and optionally email notification."""
    try:
        conn = psycopg2.connect(**DB_CONFIG)
        cursor = conn.cursor()
        cursor.execute(
            "UPDATE file_manager SET extraction_status = %s WHERE asset_id = %s",
            (status, asset_id)
        )
        conn.commit()
        cursor.close()
        conn.close()
        logger.info(f"Extraction status updated to {status} for asset_id {asset_id}")
        # Send email only if it looks valid
        if contact_email and isinstance(contact_email, str) and "@" in contact_email:
            send_extraction_email(contact_email, asset_id)
        else:
            logger.info(f"No valid contact_email provided for asset_id {asset_id}; skipping email notification")
    except Exception as e:
        logger.error(f"Failed to update extraction status for asset_id {asset_id}: {e} or mail err")

def process_pdf_with_asset(asset_id: int, file_path: str, contact_email: Optional[str] = None):
    """Process a PDF file using asset_id and file_path, converting to JSON with asset_id as machine_id."""
    print("Starting PDF processing with dynamic page range...")
    try:
        # Validate file path
        full_path = os.path.normpath(
            file_path if os.path.isabs(file_path)
            else os.path.join(MEDIA_ROOT, file_path)
        )
        logger.info(f"Checking file path: {full_path}")
        print(f"Checking file path: {full_path}")
        
        if not full_path.lower().endswith('.pdf'):
            logger.error(f"Invalid file format for {full_path}: Only PDF files are allowed")
            return {
                "status": "error",
                "message": "Only PDF files are allowed",
                "data": []
            }

        # Check if file exists
        if not os.path.exists(full_path):
            logger.error(f"PDF file not found: {full_path}")
            return {
                "status": "error",
                "message": f"PDF file not found at: {full_path}",
                "data": []
            }

        # Get PDF info for logging
        try:
            with fitz.open(full_path) as doc:
                total_pages = len(doc)
            logger.info(f"PDF '{full_path}' has {total_pages} pages - will process ALL pages")
            print(f"PDF has {total_pages} pages - processing entire document")
        except Exception as e:
            logger.error(f"Error reading PDF metadata {full_path}: {str(e)}")
            return {
                "status": "error",
                "message": f"Error reading PDF metadata: {str(e)}",
                "data": []
            }

        # Step 2: Extract procedures with dynamic page range
        config = CONFIG.copy() if CONFIG else {}
        config["pdf_path"] = full_path
        config["output_json"] = f"output/extracted_procedures_{asset_id}.json"
        # start_page and end_page will be set dynamically in extract_from_pdf

        try:
            extractor = ProcedureExtractor(config)
            procedures = extractor.extract_from_pdf(full_path)
        except Exception as e:
            logger.error(f"ProcedureExtractor failed: {str(e)}")
            return {
                "status": "error",
                "message": f"Procedure extraction failed: {str(e)}",
                "data": []
            }

        if not procedures:
            logger.warning(f"No procedures extracted from the PDF: {full_path}")
            return {
                "status": "warning",
                "message": f"No procedures extracted from the PDF. PDF may not contain maintenance procedures in expected format.",
                "data": []
            }

        # Step 3: Add asset_id as machine_id to procedures
        for procedure in procedures:
            procedure["machine_id"] = asset_id

        # Step 4: Save to JSON
        output_json = config["output_json"]
        try:
            os.makedirs(os.path.dirname(output_json), exist_ok=True)
            with open(output_json, 'w') as f:
                json.dump({"procedures": procedures}, f, indent=2)
            logger.info(f"Saved {len(procedures)} procedures to {output_json}")
            
            try:
                insert_procedures_to_db(output_json)
                logger.info(f"Inserted {len(procedures)} procedures from {output_json} into database")
                update_file_manager_status(asset_id, 1, contact_email)
                logger.info(f"Updated extraction status to 1 for asset_id {asset_id}")
            except Exception as db_err:
                logger.error(f"Failed to insert procedures or update file manager in DB: {db_err}")
                
        except Exception as e:
            logger.error(f"Error saving procedures to JSON: {str(e)}")
            return {
                "status": "error",
                "message": f"Error saving procedures: {str(e)}",
                "data": []
            }

        return {
            "status": "success",
            "message": f"Successfully processed ENTIRE PDF (all {total_pages} pages) with asset_id {asset_id} and extracted {len(procedures)} procedures",
            "procedures": procedures,
            "pdf_info": {
                "total_pages": total_pages,
                "pages_processed": f"1-{total_pages}",
                "procedures_found": len(procedures)
            }
        }

    except Exception as e:
        logger.error(f"Error processing PDF with asset_id {asset_id}: {str(e)}")
        return {
            "status": "error",
            "message": f"Error processing PDF: {str(e)}",
            "data": []
        }
        

@app.get("/v1/file_manager")
async def get_file_manager_data():
    """
    Fetch asset_id, file_path, and user email (via joins)
    for rows where extraction_status = 0.
    Then read PDF content and process each PDF.
    """
    try:
        conn = psycopg2.connect(
            dbname=os.getenv("DB_NAME", DB_CONFIG["dbname"]),
            user=os.getenv("DB_USER", DB_CONFIG["user"]),
            password=os.getenv("DB_PASSWORD", DB_CONFIG["password"]),
            host=os.getenv("DB_HOST", DB_CONFIG["host"]),
            port=os.getenv("DB_PORT", DB_CONFIG["port"]),
        )
        cur = conn.cursor()
        cur.execute("""
            SELECT 
                fm.asset_id,
                fm.file_path,
                u.email AS contact_email
            FROM file_manager fm
            INNER JOIN model_master mm 
                ON fm.asset_id = mm.id
            INNER JOIN users_mst u
                ON mm.created_by = u.id
            WHERE fm.extraction_status = 0
            AND fm.isactive = true;
        """)
        rows = cur.fetchall()
        cur.close()
        conn.close()

        result = []
        for asset_id, file_path, contact_email in rows:

            print(f"Asset ID: {asset_id}, File Path: {file_path}, Contact Email: {contact_email}")
            logger.info(f"Asset ID: {asset_id}, File Path: {file_path}, Contact Email: {contact_email}")

            # Get full path
            full_path = os.path.normpath(
                file_path if os.path.isabs(file_path)
                else os.path.join(MEDIA_ROOT, file_path)
            )

            # Read PDF content
            pdf_content = ""
            try:
                if os.path.exists(full_path):
                    logger.info(f"Reading PDF: {full_path}")
                    with fitz.open(full_path) as doc:
                        total_pages = len(doc)
                        logger.info(f"PDF has {total_pages} pages - will process ALL pages")
                        for page in doc:
                            pdf_content += page.get_text("text").strip() + "\n"
                    logger.info(f"PDF read success: {file_path}")
                else:
                    logger.warning(f"PDF not found: {full_path}")
                    pdf_content = f"PDF not found at: {full_path}"
            except Exception as e:
                logger.error(f"Error reading PDF {file_path}: {str(e)}")
                pdf_content = f"Error reading PDF: {str(e)}"

            # Process PDF using your function
            processed_result = process_pdf_with_asset(asset_id, file_path, contact_email)

            result.append({
                "asset_id": asset_id,
                "file_path": file_path,
                "contact_email": contact_email,
                "processed_data": processed_result
            })

        return {
            "status": "success",
            "message": f"Retrieved {len(result)} rows from file_manager table with extraction_status = 0. All PDFs processed with DYNAMIC page ranges.",
            "data": result
        }

    except Exception as e:
        logger.error(f"Error fetching data from file_manager table: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


def _run_extraction_job():
    global _extraction_running, _extraction_last_finished_at, _extraction_last_result, _extraction_last_error
    try:
        rows_result = []
        conn = psycopg2.connect(
            dbname=os.getenv("DB_NAME", DB_CONFIG["dbname"]),
            user=os.getenv("DB_USER", DB_CONFIG["user"]),
            password=os.getenv("DB_PASSWORD", DB_CONFIG["password"]),
            host=os.getenv("DB_HOST", DB_CONFIG["host"]),
            port=os.getenv("DB_PORT", DB_CONFIG["port"]),
        )
        cur = conn.cursor()
        cur.execute(
            """
            SELECT 
                fm.asset_id,
                fm.file_path,
                u.email AS contact_email
            FROM file_manager fm
            INNER JOIN model_master mm 
                ON fm.asset_id = mm.id
            INNER JOIN users_mst u
                ON mm.created_by = u.id
            WHERE fm.extraction_status = 0;
            """
        )
        rows = cur.fetchall()
        cur.close()
        conn.close()

        for asset_id, file_path, contact_email in rows:
            logger.info(f"BG Extract: asset={asset_id} path={file_path} email={contact_email}")
            processed_result = process_pdf_with_asset(asset_id, file_path, contact_email)
            rows_result.append({
                "asset_id": asset_id,
                "file_path": file_path,
                "contact_email": contact_email,
                "processed_data": processed_result,
            })

        _extraction_last_result = {
            "status": "success",
            "message": f"Processed {len(rows_result)} rows with DYNAMIC page ranges",
            "data": rows_result,
        }
        _extraction_last_error = None
    except Exception as e:
        logger.exception("Background extraction failed")
        _extraction_last_result = {}
        _extraction_last_error = str(e)
    finally:
        _extraction_running = False
        _extraction_last_finished_at = datetime.utcnow().isoformat()


@app.post("/api/v1/extraction/start")
async def start_extraction_background():
    global _extraction_running, _extraction_thread, _extraction_last_started_at
    with _extraction_lock:
        if _extraction_running:
            return {"status": "already_running"}
        _extraction_running = True
        _extraction_last_started_at = datetime.utcnow().isoformat()
        _extraction_thread = threading.Thread(target=_run_extraction_job, daemon=True)
        _extraction_thread.start()
    return {"status": "started", "started_at": _extraction_last_started_at}


@app.get("/api/v1/extraction/status")
async def extraction_status():
    return {
        "running": _extraction_running,
        "last_started_at": _extraction_last_started_at,
        "last_finished_at": _extraction_last_finished_at,
        "last_error": _extraction_last_error,
        "last_result_summary": _extraction_last_result.get("message") if _extraction_last_result else None,
    }

if __name__ == "__main__":
    import uvicorn
    # Get host and port from environment variables
    host = os.getenv("AI_HOST", "0.0.0.0")
    port = int(os.getenv("AI_PORT", 8000))
    uvicorn.run(app, host=host, port=port)




























# # main.py

# from fastapi import FastAPI, HTTPException
# from fastapi.middleware.cors import CORSMiddleware
# import logging
# import time
# import json
# import os
# from pathlib import Path
# import numpy as np
# import faiss
# from sentence_transformers import SentenceTransformer, CrossEncoder
# from typing import List, Dict, Optional
# import threading
# from datetime import datetime
# import hashlib
# import pickle
# import re
# import traceback
# from concurrent.futures import ThreadPoolExecutor, as_completed
# from llama_cpp import Llama
# from tqdm import tqdm
# import fitz  # PyMuPDF
# import psycopg2
# from psycopg2.extras import execute_values
# import smtplib
# from email.mime.text import MIMEText
# from email.mime.multipart import MIMEMultipart

# import os
# import multiprocessing as mp

# # Get optimal CPU count
# CPU_CORES = mp.cpu_count()

# # Set up logging
# logging.basicConfig(level=logging.INFO)
# logger = logging.getLogger(__name__)
# # Configuration via environment variables
# MEDIA_ROOT = os.getenv("MEDIA_ROOT", r"/home/uploads")

# app = FastAPI(title="PDF Extraction Service", version="1.0.0")

# # Configure CORS
# app.add_middleware(
#     CORSMiddleware,
#     allow_origins=["*"],
#     allow_credentials=True,
#     allow_methods=["*"],
#     allow_headers=["*"],
# )

# DB_CONFIG = {
#     "dbname": os.getenv("DB_NAME", "postgres"),
#     "user": os.getenv("DB_USER", "postgres"),
#     "password": os.getenv("DB_PASSWORD", "SkyrichGanapathy@13"),
#     "host": os.getenv("DB_HOST", "postgres"),
#     "port": os.getenv("DB_PORT", "5432"),
# }

# # --- Background extraction state ---
# _extraction_lock = threading.Lock()
# _extraction_thread: Optional[threading.Thread] = None
# _extraction_running: bool = False
# _extraction_last_started_at: Optional[str] = None
# _extraction_last_finished_at: Optional[str] = None
# _extraction_last_result: Dict = {}
# _extraction_last_error: Optional[str] = None

# EMAIL_HOST = os.getenv("EMAIL_HOST", "smtp.gmail.com")
# EMAIL_PORT = int(os.getenv("EMAIL_PORT", "587"))
# EMAIL_USE_TLS = os.getenv("EMAIL_USE_TLS", "true").lower() == "true"
# EMAIL_HOST_USER = os.getenv("EMAIL_HOST_USER", "")
# EMAIL_HOST_PASSWORD = os.getenv("EMAIL_HOST_PASSWORD", "")
# DEFAULT_FROM_EMAIL = os.getenv("DEFAULT_FROM_EMAIL", EMAIL_HOST_USER)

# # Define PROMPT_TEMPLATE with stricter validation
# PROMPT_TEMPLATE = """Extract maintenance procedure details from this text and output valid JSON with time interval calculations:

# PROCEDURE CONTEXT:
# Page Number: {page_number}
# Procedure Code: {procedure_code}

# MAINTENANCE SCHEDULE REFERENCE:
# Code | Frequency
# -----|----------
# A    | Daily or every 8 hours
# B    | Quarterly or every 250 hours
# C    | Six months or every 500 hours
# D    | Annual or every 1000 hours
# E    | Two years or every 2000 hours

# PROCEDURE TEXT:
# {procedure_text}

# OUTPUT FORMAT:
# {{
#     "procedures": [
#         {{
#             "code": "A-17",
#             "title": "Replace the Fuel Filters - Ford Models",
#             "description": "Replacing the gasoline fuel filter...",
#             "steps": [
#                 "Locate the fuel system components mounted undernee the engine pivot plate (viewed from bottom of engine pivot plate).",
#                 "At the pre-filter, disconnect and plug the fuel hose that goes to the fuel tank.",
#                 "Disconnect the fuel hose from the fuel pre-filter to the fuel pump, then remove the pre-filter.",
#                 "Install the new fuel pre-filter (Genie part number 52179) and connect the fuel hoses to the filter.",
#                 "Clean up any fuel that may have spilled during the installation procedure."
#             ],
#             "notes": "Perform this procedure with the engine off...",
#             "time_interval": 250,
#             "day_interval": 90,
#             "month_interval": 3,
#             "schedule_category": "Quarterly"
#         }}
#     ]
# }}

# CALCULATION RULES:
# 1. For procedure code A: 8 hours, 1 day, 0 months
# 2. For procedure code B: 250 hours, 90 days, 3 months
# 3. For procedure code C: 500 hours, 180 days, 6 months
# 4. For procedure code D: 1000 hours, 365 days, 12 months
# 5. For procedure code E: 2000 hours, 730 days, 24 months

# OUTPUT MUST:
# 1. Include ALL steps exactly as they appear in the text
# 2. Preserve all safety warnings and notes verbatim
# 3. Use the exact procedure code provided
# 4. Calculate time_intervals according to the calculation rules
# 5. Ensure 'title' is a non-empty string describing the procedure (if no title is found, generate a title based on the procedure code and first sentence of the text)
# 6. Ensure 'description' is a non-empty string summarizing the procedure
# 7. Ensure 'steps' is a non-empty list of strings
# 8. Never invent steps or information not present in the text

# EXAMPLE OUTPUT:
# {{
#     "procedures": [
#         {{
#             "code": "A-17",
#             "title": "Replace the Fuel Filters - Ford Models",
#             "description": "Replacing the gasoline fuel filter...",
#             "steps": [
#                 "Locate the fuel system components mounted undernee the engine pivot plate (viewed from bottom of engine pivot plate).",
#                 "At the pre-filter, disconnect and plug the fuel hose that goes to the fuel tank.",
#                 "Disconnect the fuel hose from the fuel pre-filter to the fuel pump, then remove the pre-filter.",
#                 "Install the new fuel pre-filter (Genie part number 52179) and connect the fuel hoses to the filter.",
#                 "Clean up any fuel that may have spilled during the installation procedure."
#             ],
#             "notes": "Perform this procedure with the engine off...",
#             "time_interval": 250,
#             "day_interval": 90,
#             "month_interval": 3,
#             "schedule_category": "Quarterly"
#         }}
#     ]
# }}"""

# class ProcedureExtractor:
#     def __init__(self, config: Dict):
#         self.config = config
#         self.debug_dir = os.path.join(os.path.dirname(config["output_json"]), "debug_logs")
#         os.makedirs(self.debug_dir, exist_ok=True)
#         self.llm = self._initialize_llm()
#         self.cache_file = f"{self.config['output_json']}.cache"
#         self.cache = self._load_cache()
        
#     def log_debug(self, message: str):
#         logger.debug(message)
    
#     def _load_cache(self) -> Dict:
#         """Load processed chunks from cache"""
#         try:
#             if os.path.exists(self.cache_file):
#                 with open(self.cache_file, "r") as f:
#                     return json.load(f)
#         except (json.JSONDecodeError, Exception) as e:
#             self._log_debug("cache_load_error.txt", f"Cache loading failed: {str(e)}")
#         return {}
    
#     def _save_cache(self):
#         """Save processed chunks to cache"""
#         try:
#             with open(self.cache_file, "w") as f:
#                 json.dump(self.cache, f)
#         except Exception as e:
#             self._log_debug("cache_save_error.txt", f"Cache saving failed: {str(e)}")
    
#     def _log_debug(self, filename: str, content: str):
#         """Save debug information to file"""
#         path = os.path.join(self.debug_dir, filename)
#         with open(path, "a", encoding="utf-8") as f:
#             f.write(content + "\n")
    
#     def _initialize_llm(self):
#         """Initialize the local LLM with optimized settings"""
#         try:
#             return Llama(
#                 model_path=self.config["model_path"],
#                 n_ctx=4096,
#                 n_gpu_layers=self.config["n_gpu_layers"],
#                 n_threads=self.config["n_threads"],
#                 verbose=False,
#                 seed=42
#             )
#         except Exception as e:
#             self._log_debug("llm_init_error.txt", f"LLM initialization failed: {str(e)}")
#             raise
    
#     def _clean_llm_output(self, output: str, procedure_code: str, procedure_text: str) -> Dict:
#         """Try multiple strategies to ensure valid JSON is extracted from LLM output."""
#         try:
#             # Try direct JSON
#             try:
#                 result = json.loads(output)
#                 if "procedures" in result:
#                     valid_procedures = []
#                     for proc in result.get("procedures", []):
#                         if not proc.get("title") or not isinstance(proc["title"], str) or not proc["title"].strip():
#                             first_sentence = procedure_text.split('.')[0].strip()[:50]
#                             proc["title"] = f"{procedure_code}: {first_sentence or 'Untitled Procedure'}"
#                             self._log_debug("invalid_procedure.txt", f"Generated fallback title for {procedure_code}: {proc['title']}")
#                         if not proc.get("description") or not isinstance(proc["description"], str) or not proc["description"].strip():
#                             proc["description"] = proc["title"]
#                             self._log_debug("invalid_procedure.txt", f"Set description to title for {procedure_code}: {proc['description']}")
#                         if not proc.get("steps") or not isinstance(proc["steps"], list) or len(proc["steps"]) == 0:
#                             proc["steps"] = [procedure_text.split('\n')[0].strip() or "No steps provided"]
#                             self._log_debug("invalid_procedure.txt", f"Set default steps for {procedure_code}: {proc['steps']}")
#                         valid_procedures.append(proc)
#                     result["procedures"] = valid_procedures
#                     return result
#             except:
#                 pass

#             # Try to extract using helper
#             json_str = self._extract_json_from_output(output)
#             if json_str:
#                 repaired = self._repair_json(json_str)
#                 try:
#                     result = json.loads(repaired)
#                     if "procedures" in result:
#                         valid_procedures = []
#                         for proc in result.get("procedures", []):
#                             if not proc.get("title") or not isinstance(proc["title"], str) or not proc["title"].strip():
#                                 first_sentence = procedure_text.split('.')[0].strip()[:50]
#                                 proc["title"] = f"{procedure_code}: {first_sentence or 'Untitled Procedure'}"
#                                 self._log_debug("invalid_procedure.txt", f"Generated fallback title for {procedure_code}: {proc['title']}")
#                             if not proc.get("description") or not isinstance(proc["description"], str) or not proc["description"].strip():
#                                 proc["description"] = proc["title"]
#                                 self._log_debug("invalid_procedure.txt", f"Set description to title for {procedure_code}: {proc['description']}")
#                             if not proc.get("steps") or not isinstance(proc["steps"], list) or len(proc["steps"]) == 0:
#                                 proc["steps"] = [procedure_text.split('\n')[0].strip() or "No steps provided"]
#                                 self._log_debug("invalid_procedure.txt", f"Set default steps for {procedure_code}: {proc['steps']}")
#                             valid_procedures.append(proc)
#                         result["procedures"] = valid_procedures
#                         return result
#                 except json.JSONDecodeError as e:
#                     self._log_debug("json_decode_error.txt", f"Error: {e}\nString: {repaired[:500]}")
            
#             logger.warning("Could not extract valid JSON after attempts.")
#             self._log_debug("llm_failed_output.txt", output)
#             return {"procedures": []}

#         except Exception as e:
#             logger.error(f"Error in _clean_llm_output: {e}")
#             self._log_debug("clean_llm_output_exception.txt", f"{str(e)}\nOutput: {output[:500]}")
#             return {"procedures": []}

#     def _extract_json_from_output(self, output: str) -> Optional[str]:
#         """Extract JSON portion from markdown or code block"""
#         code_block_match = re.search(r'(?:json)?\n(.*?)\n', output, re.DOTALL)
#         if code_block_match:
#             return code_block_match.group(1)
#         brace_match = re.search(r'\{.*\}', output, re.DOTALL)
#         if brace_match:
#             return brace_match.group(0)
#         return None
    
#     def _repair_json(self, json_str: str) -> str:
#         """Attempt to fix common JSON formatting issues"""
#         json_str = re.sub(r',\s*([}\]])', r'\1', json_str)
#         json_str = json_str.replace("'", '"')
#         json_str = re.sub(r'([{,]\s*)([a-zA-Z_][a-zA-Z0-9_])\s:', r'\1"\2":', json_str)
#         return json_str
    
#     def extract_with_llm(self, prompt: str, procedure_code: str, procedure_text: str) -> Optional[Dict]:
#         """Process text chunk with enhanced validation"""
#         chunk_hash = hashlib.md5(prompt.encode()).hexdigest()
        
#         if chunk_hash in self.cache:
#             return self.cache[chunk_hash]
        
#         for attempt in range(self.config["max_retries"]):
#             try:
#                 output = self.llm.create_chat_completion(
#                     messages=[{"role": "user", "content": prompt}],
#                     response_format={"type": "json_object"},
#                     temperature=0.0,
#                     max_tokens=1000
#                 )
                
#                 result = output['choices'][0]['message']['content']
                
#                 if self.config["debug_mode"]:
#                     self._log_debug(f"llm_output_attempt{attempt}.txt", result)
                
#                 parsed = self._clean_llm_output(result, procedure_code, procedure_text)
                
#                 if not isinstance(parsed, dict):
#                     raise ValueError("Output is not a dictionary")
#                 if "procedures" not in parsed:
#                     raise ValueError("Missing 'procedures' key")
#                 if not isinstance(parsed["procedures"], list):
#                     raise ValueError("'procedures' must be a list")
                
#                 self.cache[chunk_hash] = parsed
#                 self._save_cache()
#                 return parsed
                
#             except Exception as e:
#                 self._log_debug(f"error_attempt{attempt}.txt", f"Error: {str(e)}\nOutput: {result[:500] if 'result' in locals() else 'N/A'}")
#                 if attempt == self.config["max_retries"] - 1:
#                     self._log_debug("final_failed_output.txt", result if 'result' in locals() else "No output generated")
#                 time.sleep(1)
        
#         return {"procedures": []}
    
#     def _post_process_procedures(self, procedures: List[Dict]) -> List[Dict]:
#         """Clean and merge procedure fragments"""
#         merged = []
#         current = None
        
#         for proc in procedures:
#             if current:
#                 if len(current["content"]) < 100 or "continued" in current["content"].lower():
#                     current["content"] += "\n" + proc["content"]
#                     current["merged"] = True
#                     continue
#                 else:
#                     merged.append(current)
#             current = proc
        
#         if current:
#             merged.append(current)
        
#         return merged
    
#     def _split_by_procedures(self, text: str, page_num: int) -> List[Dict]:
#         """Split page content into individual procedures using multiple detection methods"""
#         procedures = []
#         current_procedure = None
        
#         pattern_matchers = [
#             r'^\s*([A-Z]-\d+)\s*$',
#             r'^\s*(?:Procedure|Step)\s*([A-Z]?\d+)\s*:',
#             r'^\s*Section\s+([A-Z]\d+)\s*$',
#             r'^\s*Task\s+([A-Z]-\d+\.\d+)\s*',
#             r'^\s*\d+\.\d+\.\d+\s*',
#             r'^\s*[A-Z]{2,}-\d+\s*$',
#             r'^\s*\[([A-Z]+-\d+)\]\s*'
#         ]
        
#         for line in text.split('\n'):
#             line = line.strip()
#             if not line:
#                 continue
                
#             matched_code = None
#             for pattern in pattern_matchers:
#                 match = re.match(pattern, line)
#                 if match:
#                     matched_code = match.group(1) if match.lastindex else match.group(0)
#                     break
                    
#             is_procedure_heading = (
#                 matched_code and
#                 len(line.split()) < 5 and
#                 not line.endswith('.') and
#                 not line[0].islower()
#             )
            
#             if is_procedure_heading:
#                 if current_procedure:
#                     procedures.append(current_procedure)
#                 current_procedure = {
#                     "code": matched_code.strip(),
#                     "page": page_num,
#                     "content": line + "\n",
#                     "detected_by": pattern
#                 }
#             elif current_procedure:
#                 current_procedure["content"] += line + "\n"
        
#         if current_procedure:
#             procedures.append(current_procedure)
        
#         return self._post_process_procedures(procedures)

#     def extract_from_pdf(self, pdf_path: str) -> List[Dict]:
#         """Main pipeline: Extract text from PDF and process procedures by page - DYNAMIC PAGE RANGE"""
#         logger.info(f"Extracting text from: {pdf_path}")

#         try:
#             doc = fitz.open(pdf_path)
#             total_pages = len(doc)
            
#             # DYNAMIC PAGE RANGE - Process entire PDF
#             start_page = 0  # First page (0-indexed)
#             end_page = total_pages - 1  # Last page (0-indexed)
            
#             # Update config with dynamic values
#             self.config['start_page'] = start_page + 1  # Store as 1-indexed for logging
#             self.config['end_page'] = end_page + 1      # Store as 1-indexed for logging
            
#             logger.info(f"PDF has {total_pages} pages")
#             logger.info(f"Processing ALL pages: {start_page+1}-{end_page+1}")
            
#             all_procedures = []
            
#             for page_num in range(start_page, end_page + 1):
#                 page = doc.load_page(page_num)
#                 text = page.get_text("text").strip()
                
#                 if not text:
#                     logger.warning(f"Page {page_num+1}: No text found")
#                     continue
                
#                 if self.config["debug_mode"]:
#                     self._log_debug(f"page{page_num+1}_raw.txt", text)
                
#                 procedures = self._split_by_procedures(text, page_num + 1)
                
#                 if not procedures:
#                     logger.info(f"Page {page_num+1}: No procedure codes found")
#                     continue
                
#                 logger.info(f"Page {page_num+1}: Found {len(procedures)} procedure codes")
                
#                 for proc in procedures:
#                     prompt = PROMPT_TEMPLATE.format(
#                         page_number=proc["page"],
#                         procedure_code=proc["code"],
#                         procedure_text=proc["content"]
#                     )
                    
#                     result = self.extract_with_llm(prompt, proc["code"], proc["content"])
#                     if result and result.get("procedures"):
#                         all_procedures.extend(result["procedures"])
#                         logger.info(f"Extracted procedure {proc['code']} from page {proc['page']}")
#                     else:
#                         logger.warning(f"Failed to extract procedure {proc['code']} from page {proc['page']}")
            
#             logger.info(f"TOTAL EXTRACTED: {len(all_procedures)} procedures from {total_pages} pages")
#             return all_procedures
            
#         except Exception as e:
#             logger.error(f"Failed to extract text from PDF: {str(e)}")
#             self._log_debug("pdf_extraction_error.txt", f"Error: {str(e)}")
#             return []

#     def save_results(self, procedures: List[Dict], output_path: str):
#         """Save extracted procedures to JSON file with atomic write"""
#         temp_file = f"{output_path}.tmp"
        
#         try:
#             with open(temp_file, "w", encoding="utf-8") as f:
#                 json.dump({"procedures": procedures}, f, indent=2, ensure_ascii=False)
            
#             os.replace(temp_file, output_path)
#             logger.info(f"Saved {len(procedures)} procedures to {output_path}")
        
#         except Exception as e:
#             if os.path.exists(temp_file):
#                 os.remove(temp_file)
#             logger.error(f"Failed to save results: {str(e)}")
#             self._log_debug("save_results_error.txt", f"Error: {str(e)}")
#             raise




# CONFIG = {
#     # ============= MODEL PATHS =============
#     "model_path": os.getenv("LLM_MODEL_PATH", "/models/Phi-3-mini-4k-instruct-q4.gguf"),
#     "output_json": os.getenv("OUTPUT_JSON", "extracted_procedures_final.json"),
    
#     # ============= LLAMA.CPP PARAMETERS (VALID ONLY) =============
#     "n_ctx": 4096,                    # Max context
#     "n_gpu_layers": -1,               # ✅ -1 = ALL layers on GPU
#     "n_batch": 2048,                  # ✅ DOUBLED for speed
#     "n_threads": 8,                   # CPU threads
#     "n_threads_batch": 8,             # ✅ Batch threads (valid parameter)
#     "f16_kv": True,                   # Float16 cache
#     "use_mlock": True,                # Lock in RAM
#     "use_mmap": True,                 # Memory-map file
#     "verbose": False,                 # ✅ Disable for speed
#     "seed": 42,                       # Reproducibility
    
#     # ============= APPLICATION SETTINGS =============
#     "max_workers": 4,                 # Reduced - GPU is bottleneck
#     "chunk_size": 4000,
#     "chunk_overlap": 150,
#     "chunk_batch_size": 1,            # Process 1 at a time
#     "max_retries": 2,
#     "timeout_seconds": 300,
#     "debug_mode": False,              # ✅ Disable for speed
#     "start_page": None,
#     "end_page": None,
# }




# # CONFIG = {
# #     # ============= MODEL CONFIGURATION =============
# #     "model_path": os.getenv("LLM_MODEL_PATH", "/models/Phi-3-mini-4k-instruct-q4.gguf"),
# #     "output_json": os.getenv("OUTPUT_JSON", "extracted_procedures_final.json"),
    
# #     # ============= GPU OPTIMIZATION (24GB GPU) =============
# #     "n_gpu_layers": int(os.getenv("LLM_GPU_LAYERS", "99")),  # ALL layers on GPU
# #     "n_batch": int(os.getenv("LLM_BATCH_SIZE", "1024")),     # Large batch for 24GB GPU
# #     "n_ctx": int(os.getenv("LLM_CONTEXT", "4096")),          # Max context for Phi-3
# #     "n_ubatch": int(os.getenv("LLM_UBATCH", "512")),         # Physical batch size
# #     "f16_kv": True,                                           # Float16 KV cache (faster)
# #     "use_mlock": True,                                        # Lock model in RAM
# #     "use_mmap": True,                                         # Memory-map model file
# #     "low_vram": False,                                        # 24GB = no VRAM limits
    
# #     # ============= CPU MULTI-THREADING =============
# #     "n_threads": int(os.getenv("LLM_THREADS", str(CPU_CORES))),  # Use ALL CPU cores
# #     "n_threads_batch": int(os.getenv("LLM_THREADS_BATCH", str(CPU_CORES))),  # Batch processing threads
    
# #     # ============= MULTI-PROCESSING =============
# #     "max_workers": int(os.getenv("MAX_WORKERS", "8")),       # Parallel PDF chunk processing
# #     "use_multiprocessing": True,                              # Enable multi-processing
# #     "process_pool_size": int(os.getenv("POOL_SIZE", "6")),   # Process pool for PDF extraction
    
# #     # ============= CHUNKING STRATEGY =============
# #     "chunk_size": int(os.getenv("CHUNK_SIZE", "4000")),      # Large chunks (you have resources)
# #     "chunk_overlap": int(os.getenv("CHUNK_OVERLAP", "150")), # Minimal overlap for speed
# #     "chunk_batch_size": int(os.getenv("CHUNK_BATCH", "10")), # Process 10 chunks at once
    
# #     # ============= PDF EXTRACTION =============
# #     "pdf_extraction_strategy": os.getenv("PDF_STRATEGY", "fast"),  # fast/hi_res/ocr_only
# #     "extract_images": os.getenv("EXTRACT_IMAGES", "false").lower() == "true",
# #     "infer_table_structure": True,                            # Detect tables
# #     "ocr_languages": ["eng"],                                 # OCR languages
    
# #     # ============= PERFORMANCE TUNING =============
# #     "max_procedures": None,                                   # Extract all procedures
# #     "max_retries": int(os.getenv("MAX_RETRIES", "2")),       # Fast fail
# #     "timeout_seconds": int(os.getenv("TIMEOUT", "300")),     # 5 min per chunk
# #     "debug_mode": os.getenv("DEBUG_MODE", "false").lower() == "true",  # Disable for speed
    
# #     # ============= MEMORY MANAGEMENT =============
# #     "rope_freq_base": 10000.0,
# #     "rope_freq_scale": 1.0,
# #     "vocab_only": False,
# #     "logits_all": False,                                      # Don't compute all logits
# #     "embedding": False,                                       # Not using embeddings
    
# #     # ============= DYNAMIC PAGE RANGE =============
# #     "start_page": None,  # Auto-detect first page
# #     "end_page": None,    # Auto-detect last page
# # }



# def insert_procedures_to_db(json_path: str):
#     with open(json_path, "r", encoding="utf-8") as f:
#         data = json.load(f)

#     procedures = data["procedures"]

#     conn = psycopg2.connect(
#         dbname=os.getenv("DB_NAME", DB_CONFIG["dbname"]),
#         user=os.getenv("DB_USER", DB_CONFIG["user"]),
#         password=os.getenv("DB_PASSWORD", DB_CONFIG["password"]),
#         host=os.getenv("DB_HOST", DB_CONFIG["host"]),
#         port=os.getenv("DB_PORT", DB_CONFIG["port"]),
#     )
#     cur = conn.cursor()

#     for proc in procedures:
#         machine_id = proc.get("machine_id", "unknown")
#         code = proc.get("code")
#         description = proc.get("title") or proc.get("description", "")
#         schedule_category = proc.get("schedule_category", "Unknown")

#         def extract_first(value):
#             if isinstance(value, list):
#                 return value[0] if value else 0
#             return value if isinstance(value, (int, float)) else 0

#         intervals = proc.get("time_intervals", {})
#         time_interval = extract_first(intervals.get("hours"))
#         day_interval = extract_first(intervals.get("days"))
#         month_interval = extract_first(intervals.get("months"))

#         # Check for duplicates based on description + machine_id
#         cur.execute("""
#             SELECT procedure_id FROM maintenance_procedures
#             WHERE description = %s AND machine_id = %s
#         """, (description, machine_id))
#         existing = cur.fetchone()
#         if existing:
#             print(f"⚠ Skipping duplicate: {description} for machine {machine_id}")
#             continue

#         # Insert with machine_id
#         cur.execute("""
#             INSERT INTO maintenance_procedures
#             (description, schedule_category, time_interval, day_interval, month_interval, machine_id)
#             VALUES (%s, %s, %s, %s, %s, %s)
#             RETURNING procedure_id
#         """, (
#             description,
#             schedule_category,
#             time_interval,
#             day_interval,
#             month_interval,
#             machine_id
#         ))

#         procedure_id = cur.fetchone()[0]

#         step_values = [
#             (procedure_id, idx + 1, step)
#             for idx, step in enumerate(proc.get("steps", []))
#             if step
#         ]

#         if step_values:
#             execute_values(cur, """
#                 INSERT INTO procedure_steps (procedure_id, step_no, step_description)
#                 VALUES %s
#             """, step_values)

#     conn.commit()
#     cur.close()
#     conn.close()
#     print(f"✅ Inserted {len(procedures)} procedures with machine IDs into the DB.")
    
# def send_extraction_email(contact_email: str, asset_id: int):
#     """Send email notification after extraction."""
#     try:
#         subject = f"Extraction Completed for Asset ID {asset_id}"
#         body = f"""
#         Hello,

#         Your file with Asset ID {asset_id} has been successfully processed and extracted.

#         Regards,
#         Extraction Service
#         """

#         msg = MIMEMultipart()
#         msg["From"] = DEFAULT_FROM_EMAIL
#         msg["To"] = contact_email
#         msg["Subject"] = subject
#         msg.attach(MIMEText(body, "plain"))

#         with smtplib.SMTP(EMAIL_HOST, EMAIL_PORT) as server:
#             if EMAIL_USE_TLS:
#                 server.starttls()
#             server.login(EMAIL_HOST_USER, EMAIL_HOST_PASSWORD)
#             server.send_message(msg)

#         logger.info(f"Notification email sent to {contact_email} for asset_id {asset_id}")

#     except Exception as e:
#         logger.error(f"Failed to send email to {contact_email} for asset_id {asset_id}: {e}")
    
# def update_file_manager_status(asset_id: int, status: int = 1, contact_email: Optional[str] = None):
#     """Update extraction status in file_manager table and optionally email notification."""
#     try:
#         conn = psycopg2.connect(**DB_CONFIG)
#         cursor = conn.cursor()
#         cursor.execute(
#             "UPDATE file_manager SET extraction_status = %s WHERE asset_id = %s",
#             (status, asset_id)
#         )
#         conn.commit()
#         cursor.close()
#         conn.close()
#         logger.info(f"Extraction status updated to {status} for asset_id {asset_id}")
#         # Send email only if it looks valid
#         if contact_email and isinstance(contact_email, str) and "@" in contact_email:
#             send_extraction_email(contact_email, asset_id)
#         else:
#             logger.info(f"No valid contact_email provided for asset_id {asset_id}; skipping email notification")
#     except Exception as e:
#         logger.error(f"Failed to update extraction status for asset_id {asset_id}: {e} or mail err")

# def process_pdf_with_asset(asset_id: int, file_path: str, contact_email: Optional[str] = None):
#     """Process a PDF file using asset_id and file_path, converting to JSON with asset_id as machine_id."""
#     print("Starting PDF processing with dynamic page range...")
#     try:
#         # Validate file path
#         full_path = os.path.normpath(
#             file_path if os.path.isabs(file_path)
#             else os.path.join(MEDIA_ROOT, file_path)
#         )
#         logger.info(f"Checking file path: {full_path}")
#         print(f"Checking file path: {full_path}")
        
#         if not full_path.lower().endswith('.pdf'):
#             logger.error(f"Invalid file format for {full_path}: Only PDF files are allowed")
#             return {
#                 "status": "error",
#                 "message": "Only PDF files are allowed",
#                 "data": []
#             }

#         # Check if file exists
#         if not os.path.exists(full_path):
#             logger.error(f"PDF file not found: {full_path}")
#             return {
#                 "status": "error",
#                 "message": f"PDF file not found at: {full_path}",
#                 "data": []
#             }

#         # Get PDF info for logging
#         try:
#             with fitz.open(full_path) as doc:
#                 total_pages = len(doc)
#             logger.info(f"PDF '{full_path}' has {total_pages} pages - will process ALL pages")
#             print(f"PDF has {total_pages} pages - processing entire document")
#         except Exception as e:
#             logger.error(f"Error reading PDF metadata {full_path}: {str(e)}")
#             return {
#                 "status": "error",
#                 "message": f"Error reading PDF metadata: {str(e)}",
#                 "data": []
#             }

#         # Step 2: Extract procedures with dynamic page range
#         config = CONFIG.copy() if CONFIG else {}
#         config["pdf_path"] = full_path
#         config["output_json"] = f"output/extracted_procedures_{asset_id}.json"
#         # start_page and end_page will be set dynamically in extract_from_pdf

#         try:
#             extractor = ProcedureExtractor(config)
#             procedures = extractor.extract_from_pdf(full_path)
#         except Exception as e:
#             logger.error(f"ProcedureExtractor failed: {str(e)}")
#             return {
#                 "status": "error",
#                 "message": f"Procedure extraction failed: {str(e)}",
#                 "data": []
#             }

#         if not procedures:
#             logger.warning(f"No procedures extracted from the PDF: {full_path}")
#             return {
#                 "status": "warning",
#                 "message": f"No procedures extracted from the PDF. PDF may not contain maintenance procedures in expected format.",
#                 "data": []
#             }

#         # Step 3: Add asset_id as machine_id to procedures
#         for procedure in procedures:
#             procedure["machine_id"] = asset_id

#         # Step 4: Save to JSON
#         output_json = config["output_json"]
#         try:
#             os.makedirs(os.path.dirname(output_json), exist_ok=True)
#             with open(output_json, 'w') as f:
#                 json.dump({"procedures": procedures}, f, indent=2)
#             logger.info(f"Saved {len(procedures)} procedures to {output_json}")
            
#             try:
#                 insert_procedures_to_db(output_json)
#                 logger.info(f"Inserted {len(procedures)} procedures from {output_json} into database")
#                 update_file_manager_status(asset_id, 1, contact_email)
#                 logger.info(f"Updated extraction status to 1 for asset_id {asset_id}")
#             except Exception as db_err:
#                 logger.error(f"Failed to insert procedures or update file manager in DB: {db_err}")
                
#         except Exception as e:
#             logger.error(f"Error saving procedures to JSON: {str(e)}")
#             return {
#                 "status": "error",
#                 "message": f"Error saving procedures: {str(e)}",
#                 "data": []
#             }

#         return {
#             "status": "success",
#             "message": f"Successfully processed ENTIRE PDF (all {total_pages} pages) with asset_id {asset_id} and extracted {len(procedures)} procedures",
#             "procedures": procedures,
#             "pdf_info": {
#                 "total_pages": total_pages,
#                 "pages_processed": f"1-{total_pages}",
#                 "procedures_found": len(procedures)
#             }
#         }

#     except Exception as e:
#         logger.error(f"Error processing PDF with asset_id {asset_id}: {str(e)}")
#         return {
#             "status": "error",
#             "message": f"Error processing PDF: {str(e)}",
#             "data": []
#         }
        

# @app.get("/v1/file_manager")
# async def get_file_manager_data():
#     """
#     Fetch asset_id, file_path, and user email (via joins)
#     for rows where extraction_status = 0.
#     Then read PDF content and process each PDF.
#     """
#     try:
#         conn = psycopg2.connect(
#             dbname=os.getenv("DB_NAME", DB_CONFIG["dbname"]),
#             user=os.getenv("DB_USER", DB_CONFIG["user"]),
#             password=os.getenv("DB_PASSWORD", DB_CONFIG["password"]),
#             host=os.getenv("DB_HOST", DB_CONFIG["host"]),
#             port=os.getenv("DB_PORT", DB_CONFIG["port"]),
#         )
#         cur = conn.cursor()
#         cur.execute("""
#             SELECT 
#                 fm.asset_id,
#                 fm.file_path,
#                 u.email AS contact_email
#             FROM file_manager fm
#             INNER JOIN model_master mm 
#                 ON fm.asset_id = mm.id
#             INNER JOIN users_mst u
#                 ON mm.created_by = u.id
#             WHERE fm.extraction_status = 0
#             AND fm.is_active = true;
#         """)
#         rows = cur.fetchall()
#         cur.close()
#         conn.close()

#         result = []
#         for asset_id, file_path, contact_email in rows:

#             print(f"Asset ID: {asset_id}, File Path: {file_path}, Contact Email: {contact_email}")
#             logger.info(f"Asset ID: {asset_id}, File Path: {file_path}, Contact Email: {contact_email}")

#             # Get full path
#             full_path = os.path.normpath(
#                 file_path if os.path.isabs(file_path)
#                 else os.path.join(MEDIA_ROOT, file_path)
#             )

#             # Read PDF content
#             pdf_content = ""
#             try:
#                 if os.path.exists(full_path):
#                     logger.info(f"Reading PDF: {full_path}")
#                     with fitz.open(full_path) as doc:
#                         total_pages = len(doc)
#                         logger.info(f"PDF has {total_pages} pages - will process ALL pages")
#                         for page in doc:
#                             pdf_content += page.get_text("text").strip() + "\n"
#                     logger.info(f"PDF read success: {file_path}")
#                 else:
#                     logger.warning(f"PDF not found: {full_path}")
#                     pdf_content = f"PDF not found at: {full_path}"
#             except Exception as e:
#                 logger.error(f"Error reading PDF {file_path}: {str(e)}")
#                 pdf_content = f"Error reading PDF: {str(e)}"

#             # Process PDF using your function
#             processed_result = process_pdf_with_asset(asset_id, file_path, contact_email)

#             result.append({
#                 "asset_id": asset_id,
#                 "file_path": file_path,
#                 "contact_email": contact_email,
#                 "processed_data": processed_result
#             })

#         return {
#             "status": "success",
#             "message": f"Retrieved {len(result)} rows from file_manager table with extraction_status = 0. All PDFs processed with DYNAMIC page ranges.",
#             "data": result
#         }

#     except Exception as e:
#         logger.error(f"Error fetching data from file_manager table: {str(e)}")
#         raise HTTPException(status_code=500, detail=str(e))


# def _run_extraction_job():
#     global _extraction_running, _extraction_last_finished_at, _extraction_last_result, _extraction_last_error
#     try:
#         rows_result = []
#         conn = psycopg2.connect(
#             dbname=os.getenv("DB_NAME", DB_CONFIG["dbname"]),
#             user=os.getenv("DB_USER", DB_CONFIG["user"]),
#             password=os.getenv("DB_PASSWORD", DB_CONFIG["password"]),
#             host=os.getenv("DB_HOST", DB_CONFIG["host"]),
#             port=os.getenv("DB_PORT", DB_CONFIG["port"]),
#         )
#         cur = conn.cursor()
#         cur.execute(
#             """
#             SELECT 
#                 fm.asset_id,
#                 fm.file_path,
#                 u.email AS contact_email
#             FROM file_manager fm
#             INNER JOIN model_master mm 
#                 ON fm.asset_id = mm.id
#             INNER JOIN users_mst u
#                 ON mm.created_by = u.id
#             WHERE fm.extraction_status = 0;
#             """
#         )
#         rows = cur.fetchall()
#         cur.close()
#         conn.close()

#         for asset_id, file_path, contact_email in rows:
#             logger.info(f"BG Extract: asset={asset_id} path={file_path} email={contact_email}")
#             processed_result = process_pdf_with_asset(asset_id, file_path, contact_email)
#             rows_result.append({
#                 "asset_id": asset_id,
#                 "file_path": file_path,
#                 "contact_email": contact_email,
#                 "processed_data": processed_result,
#             })

#         _extraction_last_result = {
#             "status": "success",
#             "message": f"Processed {len(rows_result)} rows with DYNAMIC page ranges",
#             "data": rows_result,
#         }
#         _extraction_last_error = None
#     except Exception as e:
#         logger.exception("Background extraction failed")
#         _extraction_last_result = {}
#         _extraction_last_error = str(e)
#     finally:
#         _extraction_running = False
#         _extraction_last_finished_at = datetime.utcnow().isoformat()


# @app.post("/api/v1/extraction/start")
# async def start_extraction_background():
#     global _extraction_running, _extraction_thread, _extraction_last_started_at
#     with _extraction_lock:
#         if _extraction_running:
#             return {"status": "already_running"}
#         _extraction_running = True
#         _extraction_last_started_at = datetime.utcnow().isoformat()
#         _extraction_thread = threading.Thread(target=_run_extraction_job, daemon=True)
#         _extraction_thread.start()
#     return {"status": "started", "started_at": _extraction_last_started_at}


# @app.get("/api/v1/extraction/status")
# async def extraction_status():
#     return {
#         "running": _extraction_running,
#         "last_started_at": _extraction_last_started_at,
#         "last_finished_at": _extraction_last_finished_at,
#         "last_error": _extraction_last_error,
#         "last_result_summary": _extraction_last_result.get("message") if _extraction_last_result else None,
#     }

# if __name__ == "__main__":
#     import uvicorn
#     # Get host and port from environment variables
#     host = os.getenv("AI_HOST", "0.0.0.0")
#     port = int(os.getenv("AI_PORT", 8000))
#     uvicorn.run(app, host=host, port=port)


