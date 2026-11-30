from pathlib import Path
import os

from dotenv import load_dotenv


PROJECT_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(PROJECT_ROOT / ".env")
DATA_DIR = Path(os.getenv("SCHOLARMIND_DATA_DIR", PROJECT_ROOT / "storage"))
DATABASE_PATH = DATA_DIR / "scholarmind.sqlite3"
PAPERS_DIR = DATA_DIR / "papers"
MAX_UPLOAD_BYTES = 50 * 1024 * 1024


def ensure_data_dirs() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    PAPERS_DIR.mkdir(parents=True, exist_ok=True)
