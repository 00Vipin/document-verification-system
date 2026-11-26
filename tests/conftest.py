import io

import pytest
from werkzeug.security import generate_password_hash

from app import create_app, repository

PASSWORD = "Passw0rd1"


@pytest.fixture
def app(tmp_path):
    return create_app({
        "TESTING": True, "SECRET_KEY": "test-key", "CSRF_ENABLED": False,
        "DATABASE": str(tmp_path / "test.db"), "UPLOAD_FOLDER": str(tmp_path / "uploads"),
        "LOG_FILE": str(tmp_path / "app.log"),
    })


def make_user(app, username, role="user"):
    with app.app_context():
        return repository.create_user(username, f"{username}@example.com",
                                      generate_password_hash(PASSWORD), role)


def login(app, username):
    client = app.test_client()
    response = client.post("/login", data={"username": username, "password": PASSWORD})
    assert response.status_code == 302
    return client


@pytest.fixture
def alice(app):
    make_user(app, "alice")
    return login(app, "alice")


@pytest.fixture
def bob(app):
    make_user(app, "bob")
    return login(app, "bob")


@pytest.fixture
def admin(app):
    make_user(app, "boss", "admin")
    return login(app, "boss")


def category_id(app, name):
    with app.app_context():
        return next(c["id"] for c in repository.list_categories() if c["name"] == name)


def upload(app, client, filename, content, category="General"):
    return client.post("/documents/upload", content_type="multipart/form-data", data={
        "category_id": str(category_id(app, category)), "file": (io.BytesIO(content), filename)})


def all_documents(app):
    with app.app_context():
        return [dict(row) for row in repository.documents_for_report(None)]
