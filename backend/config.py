import os
from dotenv import load_dotenv

load_dotenv()

# Serper.dev API keys (fallback pool: SERPER_API_KEY, SERPER_API_KEY_2 ... SERPER_API_KEY_6)
SERPER_API_KEYS: list[str] = [
    k for k in [
        os.getenv("SERPER_API_KEY", ""),
        os.getenv("SERPER_API_KEY_2", ""),
        os.getenv("SERPER_API_KEY_3", ""),
        os.getenv("SERPER_API_KEY_4", ""),
        os.getenv("SERPER_API_KEY_5", ""),
        os.getenv("SERPER_API_KEY_6", ""),
    ] if k
]
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.1-flash-lite")

_raw_db_url = os.getenv("DATABASE_URL", "postgresql+asyncpg://postgres:postgres@localhost:5432/search_intent_finder")
# Railway provides postgresql:// but asyncpg needs postgresql+asyncpg://
DATABASE_URL = _raw_db_url.replace("postgresql://", "postgresql+asyncpg://", 1) if not "asyncpg" in _raw_db_url else _raw_db_url

# Auth / JWT
JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY", "CHANGE-THIS-TO-A-RANDOM-SECRET-IN-PRODUCTION")
JWT_ALGORITHM = "HS256"
JWT_EXPIRE_MINUTES = int(os.getenv("JWT_EXPIRE_MINUTES", "1440"))  # 24 hours

# Admin user (single-user app)
ADMIN_EMAIL = os.getenv("ADMIN_EMAIL", "admin@searchintent.local")
ADMIN_USERNAME = os.getenv("ADMIN_USERNAME", "admin")
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "")  # Required on first run

SERP_LOCATION = os.getenv("SERP_LOCATION", "Mexico")
SERP_LANGUAGE = os.getenv("SERP_LANGUAGE", "es")
SERP_COUNTRY = os.getenv("SERP_COUNTRY", "mx")

OVERLAP_THRESHOLD = float(os.getenv("OVERLAP_THRESHOLD", "0.35"))
MAX_CONCURRENT_REQUESTS = int(os.getenv("MAX_CONCURRENT_REQUESTS", "3"))

UPLOAD_DIR = os.path.join(os.path.dirname(__file__), "uploads")
RESULTS_DIR = os.path.join(os.path.dirname(__file__), "results")

os.makedirs(UPLOAD_DIR, exist_ok=True)
os.makedirs(RESULTS_DIR, exist_ok=True)
