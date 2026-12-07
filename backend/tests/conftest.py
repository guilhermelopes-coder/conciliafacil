import os
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
# Testes usam SQLite em memória por padrão; defina TEST_DATABASE_URL para usar PostgreSQL.
os.environ["DATABASE_URL"] = os.environ.get("TEST_DATABASE_URL", "sqlite://")
os.environ["GEMINI_API_KEY"] = ""
os.environ.setdefault("JWT_SECRET", "segredo-de-teste-com-mais-de-32-caracteres!!")
