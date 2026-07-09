import os
import logging
from pathlib import Path
from dotenv import load_dotenv

# Load .env file
load_dotenv()

# Base directories
BASE_DIR = Path(__file__).resolve().parent
SCREENSHOTS_DIR = BASE_DIR / "screenshots"
SCREENSHOTS_DIR.mkdir(exist_ok=True)

STATE_FILE = BASE_DIR / "automation_state.json"

# Logging configuration
LOG_FILE = BASE_DIR / "automation.log"
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[
        logging.FileHandler(LOG_FILE),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("AnnotationAutomation")

# Configuration settings
ANNOTATION_URL = os.getenv("ANNOTATION_URL", "https://example.com/annotate")
USERNAME = os.getenv("ANNOTATION_USERNAME", "")
PASSWORD = os.getenv("ANNOTATION_PASSWORD", "")

# Google Maps settings
GOOGLE_MAPS_URL_TEMPLATE = "https://www.google.com/maps/@{lat},{lon},{zoom}z"
DEFAULT_ZOOM = int(os.getenv("GOOGLE_MAPS_ZOOM", "20"))  # High zoom to see building footprint clearly

# Timeouts (in ms)
TIMEOUT_PAGE_LOAD = int(os.getenv("TIMEOUT_PAGE_LOAD", "30000"))
TIMEOUT_ELEMENT = int(os.getenv("TIMEOUT_ELEMENT", "10000"))

# LLM Vision API settings (fallback for corner detection)
VISION_API_KEY = os.getenv("VISION_API_KEY", "")
VISION_API_URL = os.getenv("VISION_API_URL", "https://api.openai.com/v1/chat/completions")
VISION_MODEL = os.getenv("VISION_MODEL", "gpt-4o")
