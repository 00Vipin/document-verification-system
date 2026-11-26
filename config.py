"""Application configuration."""
import os
import secrets
from datetime import timedelta
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
INSTANCE_DIR = BASE_DIR / "instance"


def load_secret_key() -> str:
    """Use SECRET_KEY from the environment, else create one and keep it in instance/."""
    if os.environ.get("SECRET_KEY"):
        return os.environ["SECRET_KEY"]
    INSTANCE_DIR.mkdir(exist_ok=True)
    key_file = INSTANCE_DIR / "secret_key"
    if not key_file.exists():
        key_file.write_text(secrets.token_hex(32))
    return key_file.read_text().strip()


class Config:
    DATABASE = str(INSTANCE_DIR / "docverify.db")
    UPLOAD_FOLDER = str(INSTANCE_DIR / "uploads")  # outside static/, so never served directly
    LOG_FILE = str(INSTANCE_DIR / "app.log")
    MAX_FILE_SIZE = 5 * 1024 * 1024                # per-file limit: 5 MB
    MAX_CONTENT_LENGTH = 6 * 1024 * 1024           # whole request, incl. form overhead
    ALLOWED_EXTENSIONS = {"pdf", "docx", "jpg", "jpeg", "png"}
    PER_PAGE = 10
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = os.environ.get("HTTPS_ONLY") == "1"
    PERMANENT_SESSION_LIFETIME = timedelta(minutes=30)
    CSRF_ENABLED = True
