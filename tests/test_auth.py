"""Authentication, sessions, CSRF and access permissions."""
import pytest

from app import repository
from scripts.make_samples import make_pdf
from tests.conftest import PASSWORD, all_documents, make_user, upload


def register(client, **changes):
    data = {"username": "carol", "email": "carol@example.com",
            "password": PASSWORD, "confirm": PASSWORD, **changes}
    return client.post("/register", data=data)


def test_register_hashes_password(app):
    client = app.test_client()
    assert register(client).status_code == 302
    with app.app_context():
        user = repository.find_user("carol")
    assert user["password_hash"] != PASSWORD and user["role"] == "user"
    assert b"already registered" in register(client).data


@pytest.mark.parametrize("changes", [
    {"password": "short1", "confirm": "short1"}, {"confirm": "Different1"},
    {"email": "not-an-email"}, {"username": "a b"}])
def test_register_rejects_bad_input(app, changes):
    assert register(app.test_client(), **changes).status_code == 200
    with app.app_context():
        assert repository.find_user("carol") is None


@pytest.mark.parametrize("url", ["/dashboard", "/documents/", "/documents/upload",
                                 "/documents/1", "/documents/1/download", "/report.csv",
                                 "/admin/users"])
def test_pages_require_login(app, url):
    response = app.test_client().get(url)
    assert response.status_code == 302 and "/login" in response.location


def test_login_failure_lockout_and_logout(app, alice):
    alice.post("/logout")
    assert alice.get("/dashboard").status_code == 302
    for _ in range(5):
        response = alice.post("/login", data={"username": "alice", "password": "wrong"})
        assert b"Invalid username or password" in response.data
    assert alice.post("/login", data={"username": "alice", "password": PASSWORD}).status_code == 429


@pytest.mark.parametrize("target", ["https://evil.example", "//evil.example", "/\\evil.example"])
def test_no_open_redirect(app, target):
    make_user(app, "dave")
    response = app.test_client().post("/login", query_string={"next": target},
                                      data={"username": "dave", "password": PASSWORD})
    assert response.location == "/dashboard"


def test_users_cannot_touch_others_documents(app, alice, bob):
    upload(app, alice, "private.pdf", make_pdf(["secret"]))
    doc_id = all_documents(app)[0]["id"]
    assert bob.get(f"/documents/{doc_id}").status_code == 404
    assert bob.get(f"/documents/{doc_id}/download").status_code == 404
    for action in ("update", "validate", "delete"):
        assert bob.post(f"/documents/{doc_id}/{action}", data={"name": "x"}).status_code == 404
    assert b"private.pdf" not in bob.get("/documents/").data
    assert b"private.pdf" not in bob.get("/dashboard").data
    assert "private.pdf" not in bob.get("/report.csv").get_data(as_text=True)
    assert all_documents(app)[0]["name"] == "private.pdf"


def test_owner_and_admin_can_download(app, alice, admin):
    content = make_pdf(["mine"])
    upload(app, alice, "mine.pdf", content)
    for client in (alice, admin):
        response = client.get("/documents/1/download")
        assert response.data == content
        assert "attachment" in response.headers["Content-Disposition"]


def test_admin_area(app, alice, admin):
    assert alice.get("/admin/users").status_code == 403
    assert alice.post("/admin/categories", data={"name": "X"}).status_code == 403
    for url in ("/admin/users", "/admin/categories", "/admin/logs"):
        assert admin.get(url).status_code == 200
    admin.post("/admin/users/1/toggle")                 # disable alice
    assert alice.get("/dashboard").status_code == 302   # existing session ends


def test_csrf_token_required(app):
    app.config["CSRF_ENABLED"] = True
    client = app.test_client()
    assert register(client).status_code == 400
    client.get("/register")
    with client.session_transaction() as session:
        token = session["csrf_token"]
    assert register(client, csrf_token=token).status_code == 302


def test_qr_code_only_for_owner(app, alice, bob):
    upload(app, alice, "q.pdf", make_pdf(["x"]))
    response = alice.get("/documents/1/qr.png")
    assert response.status_code == 200 and response.data.startswith(b"\x89PNG")
    assert bob.get("/documents/1/qr.png").status_code == 404
    assert app.test_client().get("/documents/1/qr.png").status_code == 302
