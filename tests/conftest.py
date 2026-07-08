import pytest
import json
from src.config import TestingConfig


class FakeInsertResult:
    def __init__(self, inserted_id='507f1f77bcf86cd799439011'):
        self.inserted_id = inserted_id
        self.inserted_ids = [inserted_id]


class FakeCursor(list):
    def sort(self, *args, **kwargs):
        return self

    def limit(self, *args, **kwargs):
        return self

    def skip(self, *args, **kwargs):
        return self


class FakeCollection:
    def create_index(self, *args, **kwargs):
        return None

    def insert_one(self, *args, **kwargs):
        return FakeInsertResult()

    def insert_many(self, metrics):
        return FakeInsertResult()

    def find_one(self, *args, **kwargs):
        return None

    def find(self, *args, **kwargs):
        return FakeCursor()

    def update_one(self, *args, **kwargs):
        return None

    def aggregate(self, *args, **kwargs):
        return []

    def count_documents(self, *args, **kwargs):
        return 0

    def list_indexes(self):
        return []


class FakeDatabase:
    def __init__(self):
        self.metrics = FakeCollection()
        self.alerts = FakeCollection()

    def command(self, *args, **kwargs):
        return {'ok': 1}


class FakeMongoClient:
    def __init__(self, *args, **kwargs):
        self.db = FakeDatabase()

    def __getitem__(self, name):
        return self.db


class FakeRabbitMQ:
    def __init__(self, *args, **kwargs):
        self.connection = True
        self.channel = True
        self.messages = []

    def connect(self):
        return True

    def declare_queue(self, *args, **kwargs):
        return None

    def publish_message(self, queue_name, message):
        self.messages.append((queue_name, message))
        return True

    def close(self):
        return None


@pytest.fixture
def app(monkeypatch):
    """Create application for testing"""
    import src.api.app as app_module
    monkeypatch.setattr(app_module, 'MongoClient', FakeMongoClient)
    monkeypatch.setattr(app_module, 'RabbitMQConnection', FakeRabbitMQ)

    from src.api import create_app
    app = create_app(config=TestingConfig)
    return app


@pytest.fixture
def client(app):
    """Test client"""
    return app.test_client()


@pytest.fixture
def runner(app):
    """CLI runner"""
    return app.test_cli_runner()
