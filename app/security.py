"""Sessions, CSRF protection and access-control decorators."""
import hmac
import secrets
from functools import wraps

from flask import Flask, abort, current_app, flash, g, redirect, request, session, url_for

from . import repository


def csrf_token() -> str:
    if "csrf_token" not in session:
        session["csrf_token"] = secrets.token_hex(32)
    return session["csrf_token"]


def init_app(app: Flask) -> None:
    @app.before_request
    def load_user():
        g.user = None
        user_id = session.get("user_id")
        if user_id is not None:
            user = repository.get_user(user_id)
            if user and user["is_active"]:
                g.user = user
            else:
                session.clear()

    @app.before_request
    def check_csrf():
        if request.method == "POST" and current_app.config["CSRF_ENABLED"]:
            sent = request.form.get("csrf_token", "")
            expected = session.get("csrf_token", "")
            if not expected or not hmac.compare_digest(sent.encode(), expected.encode()):
                abort(400)

    @app.after_request
    def security_headers(response):
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'")
        if g.get("user"):
            response.headers["Cache-Control"] = "no-store"
        return response

    app.jinja_env.globals["csrf_token"] = csrf_token


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if g.user is None:
            flash("Please log in to continue.", "warning")
            return redirect(url_for("auth.login", next=request.path))
        return view(*args, **kwargs)
    return wrapped


def admin_required(view):
    @wraps(view)
    @login_required
    def wrapped(*args, **kwargs):
        if g.user["role"] != "admin":
            abort(403)
        return view(*args, **kwargs)
    return wrapped


def is_admin() -> bool:
    return g.user is not None and g.user["role"] == "admin"


def owned_document_or_404(document_id: int):
    """Fetch a document only if the current user may access it.

    Other users' documents give 404 (not 403) so that IDs cannot be probed.
    """
    document = repository.get_document(document_id)
    if document is None or (document["user_id"] != g.user["id"] and not is_admin()):
        abort(404)
    return document
