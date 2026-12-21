"""~/AbyssAI/src/config.py — paths + uncensored model support."""
from pathlib import Path
import os

BASE_DIR = Path(__file__).resolve().parent.parent
ABYSS_ROOT = BASE_DIR
DEFAULT_PDF_ROOT = BASE_DIR / "data" / "private"
PDF_ROOT = Path(os.getenv("ABYSS_PDF_ROOT", DEFAULT_PDF_ROOT))
INDEX_PATH = BASE_DIR / "abyss_index.json"
RESEARCH_SLOTS = 111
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

# Bounded request timing. 777 s held a worker and the UI for 13 minutes.
OLLAMA_CONNECT_TIMEOUT = float(os.getenv("OLLAMA_CONNECT_TIMEOUT", "5"))
OLLAMA_TIMEOUT = int(os.getenv("OLLAMA_TIMEOUT", "120"))

# Generation limits keep CPU-only inference and KV-cache memory bounded.
OLLAMA_NUM_CTX = int(os.getenv("OLLAMA_NUM_CTX", "4096"))
OLLAMA_NUM_PREDICT = int(os.getenv("OLLAMA_NUM_PREDICT", "600"))

# Cold-load guard. Models larger than this are refused unless the operator
# explicitly opts in, because a cold 8B load froze the tested 15 GiB host.
OLLAMA_MAX_MODEL_GB = float(os.getenv("OLLAMA_MAX_MODEL_GB", "4.0"))
OLLAMA_MIN_FREE_GB = float(os.getenv("OLLAMA_MIN_FREE_GB", "1.5"))
OLLAMA_MEMORY_FRACTION = float(os.getenv("OLLAMA_MEMORY_FRACTION", "0.6"))
ABYSS_ALLOW_LARGE_MODEL = os.getenv("ABYSS_ALLOW_LARGE_MODEL", "0").lower() in {
    "1", "true", "yes", "on",
}

# Model metadata for auto-detection
MODEL_METADATA = {
    1: {"parameters": "3B", "context": "131072", "quantization": "Q4_K_M", "description": "Small - weak machines"},
    2: {"parameters": "8B", "context": "131072", "quantization": "Q4_K_M", "description": "Balanced - default"},
    3: {"parameters": "70B", "context": "131072", "quantization": "Q4_K_M", "description": "Large - strong machines"},
    4: {"parameters": "34B", "context": "131072", "quantization": "Q4_K_M", "description": "Code-specialized"},
}