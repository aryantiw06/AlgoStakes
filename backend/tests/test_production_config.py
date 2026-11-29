"""Production deployment configuration guards."""
from pathlib import Path

from backend.app.core.config import (
    DEFAULT_DATABASE_URL,
    Settings,
    normalize_async_database_url,
    parse_cors_origins,
)


def test_local_sqlite_fallback_when_database_url_unset():
    settings = Settings(_env_file=None)
    assert settings.DATABASE_URL == DEFAULT_DATABASE_URL
    assert settings.DATABASE_URL.startswith("sqlite+aiosqlite:///")
    assert settings.SYNC_DATABASE_URL.startswith("sqlite:///")


def test_render_postgres_url_is_normalized_for_async_and_sync_use():
    settings = Settings(
        _env_file=None,
        DATABASE_URL="postgres://user:pass@host:5432/algostakes",
    )
    assert settings.DATABASE_URL == "postgresql+psycopg://user:pass@host:5432/algostakes"
    assert settings.SYNC_DATABASE_URL == "postgresql://user:pass@host:5432/algostakes"


def test_driverless_postgresql_url_is_normalized():
    settings = Settings(
        _env_file=None,
        DATABASE_URL="postgresql://user:pass@host/algostakes",
    )
    assert settings.DATABASE_URL == "postgresql+psycopg://user:pass@host/algostakes"
    assert normalize_async_database_url("sqlite+aiosqlite:///local.db") == (
        "sqlite+aiosqlite:///local.db"
    )


def test_cors_origins_are_parsed_from_comma_separated_environment():
    assert parse_cors_origins(
        " https://app.vercel.app/ , http://localhost:3001 , "
    ) == [
        "https://app.vercel.app",
        "http://localhost:3001",
    ]
    settings = Settings(
        _env_file=None,
        CORS_ORIGINS="https://algostakes.vercel.app",
    )
    assert settings.CORS_ORIGINS == "https://algostakes.vercel.app"


def test_backend_dependencies_and_wiring_are_deployment_ready():
    root = Path(__file__).resolve().parents[2]
    requirements = (root / "backend/requirements.txt").read_text()
    database = (root / "backend/app/core/database.py").read_text()
    main = (root / "backend/app/main.py").read_text()

    assert "psycopg[binary]" in requirements
    assert "if IS_SQLITE_DATABASE:" in database
    assert 'engine_options["connect_args"] = {"check_same_thread": False}' in database
    assert "parse_cors_origins(settings.CORS_ORIGINS)" in main
    assert "allow_origins=CORS_ORIGINS" in main


def test_frontend_uses_vite_api_url_with_relative_fallback():
    root = Path(__file__).resolve().parents[2]
    client = (root / "frontend/src/api/client.ts").read_text()

    assert "import.meta.env.VITE_API_URL" in client
    assert "import.meta.env.VITE_API_BASE_URL" in client
    assert "return '/api/v1'" in client
    assert "baseURL: API_BASE_URL" in client
