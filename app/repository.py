"""All SQL lives here (CRUD operations). Every value is passed as a bound parameter."""
import logging

from .db import get_db

log = logging.getLogger(__name__)


def _all(sql: str, params: tuple | list = ()):
    return get_db().execute(sql, params).fetchall()


def _one(sql: str, params: tuple | list = ()):
    return get_db().execute(sql, params).fetchone()


def _write(sql: str, params: tuple | list = ()) -> int:
    connection = get_db()
    with connection:  # commits, or rolls back on error
        return connection.execute(sql, params).lastrowid


# ---------- users ----------
def create_user(username: str, email: str, password_hash: str, role: str = "user") -> int:
    return _write("INSERT INTO users (username, email, password_hash, role) VALUES (?, ?, ?, ?)",
                  (username, email, password_hash, role))


def get_user(user_id: int):
    return _one("SELECT * FROM users WHERE id = ?", (user_id,))


def find_user(username: str):
    return _one("SELECT * FROM users WHERE username = ?", (username,))


def list_users():
    return _all("""SELECT u.*, COUNT(d.id) AS document_count FROM users u
                   LEFT JOIN documents d ON d.user_id = u.id GROUP BY u.id ORDER BY u.id""")


def set_user_active(user_id: int, active: bool) -> None:
    _write("UPDATE users SET is_active = ? WHERE id = ?", (int(active), user_id))


# ---------- categories ----------
def list_categories():
    return _all("SELECT * FROM categories ORDER BY name")


def get_category(category_id: int):
    return _one("SELECT * FROM categories WHERE id = ?", (category_id,))


def create_category(name: str, keywords: str, fields: str) -> int:
    return _write("INSERT INTO categories (name, required_keywords, mandatory_fields) VALUES (?, ?, ?)",
                  (name, keywords, fields))


def update_category(category_id: int, name: str, keywords: str, fields: str) -> None:
    _write("UPDATE categories SET name = ?, required_keywords = ?, mandatory_fields = ? WHERE id = ?",
           (name, keywords, fields, category_id))


# ---------- documents ----------
DOCUMENT_SELECT = """SELECT d.*, c.name AS category_name, u.username AS owner
                     FROM documents d
                     JOIN categories c ON c.id = d.category_id
                     JOIN users u ON u.id = d.user_id"""


def create_document(**fields) -> int:
    columns = ", ".join(fields)  # column names come from our code, never from the user
    marks = ", ".join("?" * len(fields))
    return _write(f"INSERT INTO documents ({columns}) VALUES ({marks})", list(fields.values()))


def get_document(document_id: int):
    return _one(f"{DOCUMENT_SELECT} WHERE d.id = ?", (document_id,))


def find_by_hash(user_id: int, sha256: str):
    return _one("SELECT id, name FROM documents WHERE user_id = ? AND sha256 = ?", (user_id, sha256))


def update_document(document_id: int, **fields) -> None:
    assignments = ", ".join(f"{column} = ?" for column in fields)
    _write(f"UPDATE documents SET {assignments}, updated_at = datetime('now', 'localtime') WHERE id = ?",
           [*fields.values(), document_id])


def delete_document(document_id: int) -> None:
    _write("DELETE FROM documents WHERE id = ?", (document_id,))


def _filters(owner_id, name="", category_id=None, document_id=None, status="",
             date_from="", date_to=""):
    """Build the WHERE clause. owner_id=None means all users (administrators only)."""
    clauses, params = [], []
    if owner_id is not None:
        clauses.append("d.user_id = ?")
        params.append(owner_id)
    if name:
        escaped = name.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        clauses.append("d.name LIKE ? ESCAPE '\\'")
        params.append(f"%{escaped}%")
    for column, value in (("d.category_id", category_id), ("d.id", document_id),
                          ("d.validation_status", status)):
        if value not in (None, ""):
            clauses.append(f"{column} = ?")
            params.append(value)
    if date_from:
        clauses.append("date(d.uploaded_at) >= ?")
        params.append(date_from)
    if date_to:
        clauses.append("date(d.uploaded_at) <= ?")
        params.append(date_to)
    where = f" WHERE {' AND '.join(clauses)}" if clauses else ""
    return where, params


def search_documents(owner_id, page: int = 1, per_page: int = 10, **filters):
    """Return (rows for one page, total matching rows)."""
    where, params = _filters(owner_id, **filters)
    total = _one(f"SELECT COUNT(*) FROM documents d{where}", params)[0]
    rows = _all(f"{DOCUMENT_SELECT}{where} ORDER BY d.uploaded_at DESC, d.id DESC LIMIT ? OFFSET ?",
                [*params, per_page, (page - 1) * per_page])
    return rows, total


def documents_for_report(owner_id):
    where, params = _filters(owner_id)
    return _all(f"{DOCUMENT_SELECT}{where} ORDER BY d.id", params)


# ---------- validation results ----------
def replace_validation_results(document_id: int, checks: list) -> None:
    connection = get_db()
    with connection:
        connection.execute("DELETE FROM validation_results WHERE document_id = ?", (document_id,))
        connection.executemany(
            "INSERT INTO validation_results (document_id, check_name, passed, detail) VALUES (?, ?, ?, ?)",
            [(document_id, c.name, int(c.passed), c.detail) for c in checks])


def get_validation_results(document_id: int):
    return _all("SELECT * FROM validation_results WHERE document_id = ? ORDER BY id", (document_id,))


# ---------- activity logs ----------
def log_activity(user_id, action: str, detail: str = "") -> None:
    log.info("user=%s action=%s detail=%r", user_id, action, detail)
    _write("INSERT INTO activity_logs (user_id, action, detail) VALUES (?, ?, ?)",
           (user_id, action, detail))


def recent_activity(limit: int = 100):
    return _all("""SELECT a.*, u.username FROM activity_logs a
                   LEFT JOIN users u ON u.id = a.user_id ORDER BY a.id DESC LIMIT ?""", (limit,))
