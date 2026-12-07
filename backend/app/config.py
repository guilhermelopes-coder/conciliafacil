"""Configurações da aplicação, lidas de variáveis de ambiente (.env)."""
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "ConciliaFácil"
    database_url: str = "postgresql+psycopg://concilia:concilia@localhost:5432/conciliafacil"

    # Segurança
    jwt_secret: str = "troque-esta-chave-em-producao-use-32-caracteres-ou-mais"
    jwt_algorithm: str = "HS256"
    jwt_expira_minutos: int = 480

    # Usuário administrador criado no primeiro start
    admin_email: str = "admin@conciliafacil.com.br"
    admin_senha: str = "Admin@123"
    admin_nome: str = "Administrador"

    # Gemini (a chave NUNCA vai para o frontend)
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.6-flash"

    # CORS (frontend em desenvolvimento)
    cors_origins: str = "http://localhost:5173,http://localhost:8080"

    # Upload
    tamanho_maximo_upload_mb: int = 20


@lru_cache
def get_settings() -> Settings:
    return Settings()
