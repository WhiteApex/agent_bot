import os
from pathlib import Path

def _abs(path_like: str | Path) -> Path:
    # превращает в абсолютный путь, разворачивает ~, не требует существования
    return Path(path_like).expanduser().resolve()

# 1) Абсолютный дефолт: /data
DATA_DIR = _abs(os.getenv("DATA_DIR", "/data"))

# 2) Если задан DB_PATH — делаем его абсолютным, иначе используем /data/db.db
_db_env = os.getenv("DB_PATH")
DB_PATH = _abs(_db_env) if _db_env else DATA_DIR / "db.db"

# Гарантируем, что существует папка, где будет лежать БД
DB_PATH.parent.mkdir(parents=True, exist_ok=True)

# Мягкая миграция со старого пути (если раньше был bot_data.db в корне проекта)
BASE_DIR = Path(__file__).resolve().parents[1]
OLD_DB = BASE_DIR / "bot_data.db"
if OLD_DB.exists() and not DB_PATH.exists():
    try:
        OLD_DB.replace(DB_PATH)
    except Exception:
        pass
