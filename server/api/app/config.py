import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "mysql+pymysql://root:password@localhost:3306/bhoomiai",
)
JWT_SECRET = os.getenv("JWT_SECRET", "")
JWT_ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "30"))
REFRESH_TOKEN_EXPIRE_DAYS = int(os.getenv("REFRESH_TOKEN_EXPIRE_DAYS", "7"))
CORS_ORIGINS = [o.strip() for o in os.getenv("CORS_ORIGINS", "http://localhost:3000").split(",")]

# Image uploads
UPLOAD_DIR = Path(os.getenv("UPLOAD_DIR", "uploads"))
MAX_UPLOAD_MB = int(os.getenv("MAX_UPLOAD_MB", "8"))
MAX_UPLOAD_BYTES = MAX_UPLOAD_MB * 1024 * 1024

# Machine-learning package (project_root/ml). Override with ML_DIR if you keep it elsewhere.
ML_DIR = Path(os.getenv("ML_DIR", str(Path(__file__).resolve().parents[3] / "ml")))

if len(JWT_SECRET) < 32:
    raise RuntimeError(
        "JWT_SECRET is missing or too short. Set a random string of 32+ characters in .env "
        '(generate one with: python -c "import secrets; print(secrets.token_urlsafe(48))")'
    )
