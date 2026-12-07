"""~/AbyssAI/src/config.py — paths + uncensored model support."""
from pathlib import Path
import os

BASE_DIR = Path(__file__).resolve().parent.parent
ABYSS_ROOT = BASE_DIR
PDF_ROOT = Path(os.getenv("ABYSS_PDF_ROOT", BASE_DIR / "data" / "private"))
INDEX_PATH = BASE_DIR / "abyss_index.json"
CHUNK_SIZE = 160
CHUNK_STRIDE = 80

# Ollama configuration - uncensored model options
# Version 1: Small (3B) - weak machines
OLLAMA_MODEL_V1 = os.getenv("OLLAMA_MODEL_V1", "phi3:3.8b")
# Version 2: Medium (8B) - balanced (default)
OLLAMA_MODEL_V2 = os.getenv("OLLAMA_MODEL_V2", "gurubot/TopicalStorm-uncensored:latest")
# Version 3: Large (70B) - strong machines only
OLLAMA_MODEL_V3 = os.getenv("OLLAMA_MODEL_V3", "llama3:70b-q4_0")
# Version 4: Code-specialized
OLLAMA_MODEL_V4 = os.getenv("OLLAMA_MODEL_V4", "codellama:34b-q4_0")

# Default active model version
ACTIVE_MODEL_VERSION = int(os.getenv("ACTIVE_MODEL_VERSION", "2"))

# Select model based on version
if ACTIVE_MODEL_VERSION == 1:
    OLLAMA_MODEL = OLLAMA_MODEL_V1
elif ACTIVE_MODEL_VERSION == 2:
    OLLAMA_MODEL = OLLAMA_MODEL_V2
elif ACTIVE_MODEL_VERSION == 3:
    OLLAMA_MODEL = OLLAMA_MODEL_V3
else:
    OLLAMA_MODEL = OLLAMA_MODEL_V4

OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434").rstrip("/")
OLLAMA_TIMEOUT = int(os.getenv("OLLAMA_TIMEOUT", "777"))

# Model metadata for auto-detection
MODEL_METADATA = {
    1: {"parameters": "3B", "context": "131072", "quantization": "Q4_K_M", "description": "Small - weak machines"},
    2: {"parameters": "8B", "context": "131072", "quantization": "Q4_K_M", "description": "Balanced - default"},
    3: {"parameters": "70B", "context": "131072", "quantization": "Q4_K_M", "description": "Large - strong machines"},
    4: {"parameters": "34B", "context": "131072", "quantization": "Q4_K_M", "description": "Code-specialized"},
}