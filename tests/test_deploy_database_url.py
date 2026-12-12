from app.core.config import Settings


def _url(raw: str) -> str:
    return Settings(DATABASE_URL=raw).DATABASE_URL


def test_neon_style_url_becomes_async_and_ssl():
    out = _url("postgresql://u:p@ep-x.ap-southeast-1.aws.neon.tech/db?sslmode=require&channel_binding=require")
    assert out == "postgresql+asyncpg://u:p@ep-x.ap-southeast-1.aws.neon.tech/db?ssl=require"


def test_postgres_scheme_and_already_correct_urls():
    assert _url("postgres://u:p@h/db").startswith("postgresql+asyncpg://u:p@h/db")
    assert _url("postgresql+asyncpg://u:p@h/db?ssl=require") == "postgresql+asyncpg://u:p@h/db?ssl=require"


def test_sqlite_untouched():
    assert _url("sqlite+aiosqlite:///./x.db") == "sqlite+aiosqlite:///./x.db"
