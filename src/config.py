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

# Ollama configuration - UNCENSORED MODELS ONLY.
# V1: Small (3B) - weak machines / CPU-only hosts
OLLAMA_MODEL_V1 = os.getenv("OLLAMA_MODEL_V1", "nchapman/dolphin3.0-llama3:3b")
# V2: Medium (8B) - balanced, uncensored
OLLAMA_MODEL_V2 = os.getenv("OLLAMA_MODEL_V2", "gurubot/TopicalStorm-uncensored:latest")
# V3: Large (70B) - strong machines only, uncensored
OLLAMA_MODEL_V3 = os.getenv("OLLAMA_MODEL_V3", "dolphin-llama3:70b")
# V4: Code-specialized, uncensored
OLLAMA_MODEL_V4 = os.getenv("OLLAMA_MODEL_V4", "dolphincoder:latest")

# Default active model version: V1 Dolphin 3B runs on the CPU-only host.
ACTIVE_MODEL_VERSION = int(os.getenv("ACTIVE_MODEL_VERSION", "1"))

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

# Long-form requests: 1333 seconds, long context, no generation cap.
OLLAMA_CONNECT_TIMEOUT = float(os.getenv("OLLAMA_CONNECT_TIMEOUT", "5"))
OLLAMA_TIMEOUT = int(os.getenv("OLLAMA_TIMEOUT", "1333"))

# 32k context covers long confessions while remaining loadable on this host.
OLLAMA_NUM_CTX = int(os.getenv("OLLAMA_NUM_CTX", "32768"))
# -1 means unlimited generation; the read timeout is the only stop.
OLLAMA_NUM_PREDICT = int(os.getenv("OLLAMA_NUM_PREDICT", "-1"))

# Cold-load guard. Large models are allowed up to 8 GiB; above that the
# operator must opt in explicitly.
OLLAMA_MAX_MODEL_GB = float(os.getenv("OLLAMA_MAX_MODEL_GB", "8.0"))
OLLAMA_MIN_FREE_GB = float(os.getenv("OLLAMA_MIN_FREE_GB", "1.0"))
OLLAMA_MEMORY_FRACTION = float(os.getenv("OLLAMA_MEMORY_FRACTION", "0.7"))
ABYSS_ALLOW_LARGE_MODEL = os.getenv("ABYSS_ALLOW_LARGE_MODEL", "0").lower() in {
    "1", "true", "yes", "on",
}

# Model metadata (all uncensored)
MODEL_METADATA = {
    1: {"parameters": "3B", "context": "131072", "quantization": "Q4_K_M", "description": "Small uncensored - Dolphin 3.0 3B"},
    2: {"parameters": "8B", "context": "131072", "quantization": "Q4_K_M", "description": "Balanced uncensored - TopicalStorm 8B"},
    3: {"parameters": "70B", "context": "8192", "quantization": "Q4_K_M", "description": "Large uncensored - Dolphin Llama3 70B"},
    4: {"parameters": "7B", "context": "16384", "quantization": "Q4_K_M", "description": "Code uncensored - DolphinCoder 7B"},
}
