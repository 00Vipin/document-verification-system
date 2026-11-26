"""Upload, search, view, download, rename, re-categorise, validate and delete."""
import logging
import math
import re

from flask import (Blueprint, Response, current_app, flash, g, redirect, render_template,
                   request, send_file, url_for)

from .. import repository
from ..security import is_admin, login_required, owned_document_or_404
from ..services import documents as service
from ..services import qr, storage
from ..services.validation import STATUSES

bp = Blueprint("documents", __name__, url_prefix="/documents")
log = logging.getLogger(__name__)


def _positive_int(value):
    """Return a sensible positive integer, or None."""
    return int(value) if value and re.fullmatch(r"[1-9][0-9]{0,8}", value) else None


@bp.route("/")
@login_required
def index():
    args = request.args
    raw_id = args.get("document_id", "").strip()
    filters = {
        "name": args.get("name", "").strip(),
        "category_id": _positive_int(args.get("category_id")),
        "document_id": _positive_int(raw_id) or (-1 if raw_id else None),  # bad ID matches nothing
        "status": args.get("status") if args.get("status") in STATUSES else "",
        "date_from": args.get("date_from", ""),
        "date_to": args.get("date_to", ""),
    }
    page = _positive_int(args.get("page")) or 1
    per_page = current_app.config["PER_PAGE"]
    owner_id = None if is_admin() else g.user["id"]
    rows, total = repository.search_documents(owner_id, page, per_page, **filters)
    query = {k: v for k, v in args.items() if k != "page"}
    return render_template("documents/list.html", documents=rows, total=total, page=page,
                           pages=max(1, math.ceil(total / per_page)), query=query,
                           categories=repository.list_categories(), statuses=STATUSES)


@bp.route("/upload", methods=["GET", "POST"])
@login_required
def upload():
    if request.method == "POST":
        try:
            document_id, duplicate = service.upload(
                g.user["id"], request.files.get("file"),
                _positive_int(request.form.get("category_id")))
        except storage.UploadError as error:
            repository.log_activity(g.user["id"], "upload_rejected", str(error))
            flash(str(error), "danger")
        except OSError:
            log.exception("Upload could not be saved")
            flash("The file could not be saved. Please try again.", "danger")
        else:
            flash("Document uploaded and checked.", "success")
            if duplicate:
                flash(f"Note: you already uploaded identical content as '{duplicate}'.", "warning")
            return redirect(url_for("documents.detail", document_id=document_id))
    return render_template("documents/upload.html", categories=repository.list_categories(),
                           max_mb=current_app.config["MAX_FILE_SIZE"] // (1024 * 1024))


@bp.route("/<int:document_id>")
@login_required
def detail(document_id):
    document = owned_document_or_404(document_id)
    return render_template("documents/detail.html", document=document,
                           results=repository.get_validation_results(document_id),
                           categories=repository.list_categories())


@bp.route("/<int:document_id>/qr.png")
@login_required
def qr_code(document_id):
    owned_document_or_404(document_id)
    url = url_for("documents.detail", document_id=document_id, _external=True)
    return Response(qr.make_png(url), mimetype="image/png")


@bp.route("/<int:document_id>/download")
@login_required
def download(document_id):
    document = owned_document_or_404(document_id)
    path = storage.resolve_path(current_app.config["UPLOAD_FOLDER"], document["stored_path"])
    if not path.is_file():
        flash("The stored file is missing.", "danger")
        return redirect(url_for("documents.detail", document_id=document_id))
    repository.log_activity(g.user["id"], "download", f"#{document_id}")
    return send_file(path, as_attachment=True, download_name=document["name"])


@bp.route("/<int:document_id>/update", methods=["POST"])
@login_required
def update(document_id):
    document = owned_document_or_404(document_id)
    category_id = _positive_int(request.form.get("category_id"))
    try:
        if category_id is None or repository.get_category(category_id) is None:
            raise storage.UploadError("Choose a category.")
        new_name = service.rename(document, request.form.get("name", ""))
    except storage.UploadError as error:
        flash(str(error), "danger")
    else:
        repository.update_document(document_id, category_id=category_id)
        service.run_validation(document_id)
        repository.log_activity(g.user["id"], "update", f"#{document_id} {new_name}")
        flash("Document updated.", "success")
    return redirect(url_for("documents.detail", document_id=document_id))


@bp.route("/<int:document_id>/validate", methods=["POST"])
@login_required
def validate(document_id):
    owned_document_or_404(document_id)
    status = service.run_validation(document_id)
    repository.log_activity(g.user["id"], "validate", f"#{document_id} {status}")
    flash(f"Validation result: {status}", "info")
    return redirect(url_for("documents.detail", document_id=document_id))


@bp.route("/<int:document_id>/delete", methods=["POST"])
@login_required
def delete(document_id):
    document = owned_document_or_404(document_id)
    service.delete(document)
    repository.log_activity(g.user["id"], "delete", f"#{document_id} {document['name']}")
    flash("Document deleted.", "success")
    return redirect(url_for("documents.index"))
