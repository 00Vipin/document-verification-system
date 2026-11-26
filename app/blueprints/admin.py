"""Administrator pages: users, categories (validation rules) and activity logs."""
import sqlite3

from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for

from .. import repository
from ..security import admin_required
from ..services.validation import split_rules

bp = Blueprint("admin", __name__, url_prefix="/admin")


@bp.route("/users")
@admin_required
def users():
    return render_template("admin/users.html", users=repository.list_users())


@bp.route("/users/<int:user_id>/toggle", methods=["POST"])
@admin_required
def toggle_user(user_id):
    user = repository.get_user(user_id)
    if user is None:
        abort(404)
    if user_id == g.user["id"]:
        flash("You cannot deactivate your own account.", "danger")
    else:
        repository.set_user_active(user_id, not user["is_active"])
        repository.log_activity(g.user["id"], "user_toggle", user["username"])
        flash("User updated.", "success")
    return redirect(url_for("admin.users"))


@bp.route("/categories", methods=["GET", "POST"])
@admin_required
def categories():
    if request.method == "POST":
        name = request.form.get("name", "").strip()[:50]
        keywords = ", ".join(split_rules(request.form.get("keywords", "")))
        fields = ", ".join(split_rules(request.form.get("fields", "")))
        category_id = request.form.get("category_id", type=int)
        try:
            if not name:
                flash("Category name is required.", "danger")
            else:
                if category_id:
                    repository.update_category(category_id, name, keywords, fields)
                else:
                    repository.create_category(name, keywords, fields)
                repository.log_activity(g.user["id"], "category_saved", name)
                flash("Category saved. Re-run validation on existing documents to apply it.", "success")
        except sqlite3.IntegrityError:
            flash("A category with that name already exists.", "danger")
        return redirect(url_for("admin.categories"))
    return render_template("admin/categories.html", categories=repository.list_categories())


@bp.route("/logs")
@admin_required
def logs():
    return render_template("admin/logs.html", logs=repository.recent_activity())
