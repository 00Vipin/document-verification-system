"""Registration, login and logout."""
import re
import sqlite3
import time

from flask import Blueprint, current_app, flash, g, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

from .. import repository
from ..security import login_required

bp = Blueprint("auth", __name__)

MAX_ATTEMPTS, LOCK_SECONDS = 5, 300
# Used when the username does not exist, so both cases take the same time.
DUMMY_HASH = generate_password_hash("not-a-real-password")


def registration_errors(username: str, email: str, password: str, confirm: str) -> list:
    errors = []
    if not re.fullmatch(r"[A-Za-z0-9_]{3,30}", username):
        errors.append("Username: 3-30 letters, digits or underscores.")
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        errors.append("Enter a valid email address.")
    if len(password) < 8 or not re.search(r"[A-Za-z]", password) or not re.search(r"\d", password):
        errors.append("Password: at least 8 characters with a letter and a digit.")
    if password != confirm:
        errors.append("Passwords do not match.")
    return errors


@bp.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        email = request.form.get("email", "").strip()
        password = request.form.get("password", "")
        errors = registration_errors(username, email, password, request.form.get("confirm", ""))
        if not errors:
            try:
                user_id = repository.create_user(username, email, generate_password_hash(password))
            except sqlite3.IntegrityError:
                errors.append("That username or email is already registered.")
            else:
                repository.log_activity(user_id, "register", username)
                flash("Account created. Please log in.", "success")
                return redirect(url_for("auth.login"))
        for message in errors:
            flash(message, "danger")
    return render_template("auth/register.html")


def _safe_next(target: str) -> str:
    """Only allow redirects inside this site."""
    if target.startswith("/") and not target.startswith("//") and "\\" not in target \
            and target.isprintable():
        return target
    return url_for("dashboard.home")


@bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        # In-memory throttle: (failures, time of last failure) per username and address.
        failures = current_app.extensions.setdefault("login_failures", {})
        key = (username.lower(), request.remote_addr)
        count, last = failures.get(key, (0, 0.0))
        if time.time() - last > LOCK_SECONDS:
            count = 0
        if count >= MAX_ATTEMPTS:
            flash("Too many failed attempts. Try again in 5 minutes.", "danger")
            return render_template("auth/login.html"), 429

        user = repository.find_user(username)
        matches = check_password_hash(user["password_hash"] if user else DUMMY_HASH, password)
        if user and matches and user["is_active"]:
            failures.pop(key, None)
            session.clear()  # new session on login
            session.permanent = True
            session["user_id"] = user["id"]
            repository.log_activity(user["id"], "login")
            return redirect(_safe_next(request.args.get("next", "")))
        failures[key] = (count + 1, time.time())
        repository.log_activity(user["id"] if user else None, "login_failed", username[:30])
        flash("Invalid username or password.", "danger")
    return render_template("auth/login.html")


@bp.route("/logout", methods=["POST"])
@login_required
def logout():
    repository.log_activity(g.user["id"], "logout")
    session.clear()
    flash("You have been logged out.", "success")
    return redirect(url_for("auth.login"))
