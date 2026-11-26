"""Statistics page and CSV report."""
from flask import Blueprint, Response, g, render_template

from .. import repository
from ..security import is_admin, login_required
from ..services import reports

bp = Blueprint("dashboard", __name__)


def _owner():
    return None if is_admin() else g.user["id"]


@bp.route("/dashboard")
@login_required
def home():
    recent, _ = repository.search_documents(_owner(), page=1, per_page=5)
    return render_template("dashboard.html", stats=reports.dashboard_stats(_owner()), recent=recent)


@bp.route("/report.csv")
@login_required
def export():
    return Response(reports.export_csv(_owner()), mimetype="text/csv",
                    headers={"Content-Disposition": "attachment; filename=documents_report.csv"})
