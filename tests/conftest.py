import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
import pytest
from filestudio.config import Settings
from filestudio.server import create_app
from filestudio.tools import Studio


@pytest.fixture
def settings(tmp_path):
    return Settings(storage_dir=str(tmp_path / "f"), public_url="https://x.test", signing_secret="s3cret",
                    api_keys="alice:KEYA,bob:KEYB", max_requests_per_minute=1000)


@pytest.fixture
def studio(settings):
    return Studio(settings)


@pytest.fixture
def client(settings):
    return create_app(settings).test_client()
