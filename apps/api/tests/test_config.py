from app.config import Settings


def test_render_postgres_url_uses_installed_psycopg_driver() -> None:
    settings = Settings(DATABASE_URL="postgresql://preview:secret@db:5432/floorplan")

    assert settings.database_url == "postgresql+psycopg://preview:secret@db:5432/floorplan"


def test_explicit_sqlalchemy_driver_url_is_preserved() -> None:
    url = "postgresql+psycopg://floorplan:floorplan@localhost:5432/floorplan"

    assert Settings(DATABASE_URL=url).database_url == url
