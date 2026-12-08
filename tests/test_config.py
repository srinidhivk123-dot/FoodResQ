
from app.core.config import settings


def test_app_configuration():
    assert settings.app_name == "FoodResQ API"
    assert settings.app_version == "1.0.0"
    assert settings.environment == "development"


def test_database_configuration():
    assert settings.database_url == "sqlite:///./foodresq.db"
