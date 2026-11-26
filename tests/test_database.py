"""CRUD operations, file management, search, pagination and reports."""
from pathlib import Path

from app import repository
from app.services import reports
from app.services.validation import has_field, has_keyword
from scripts.make_samples import make_pdf
from tests.conftest import all_documents, category_id, upload


def test_create_read_update_delete(app, alice):
    upload(app, alice, "doc.pdf", make_pdf(["hello world"]))
    document = all_documents(app)[0]                                   # create + read
    assert "hello world" in document["extracted_text"]

    invoice = category_id(app, "Invoice")                              # update
    alice.post(f"/documents/{document['id']}/update", data={"name": "renamed", "category_id": invoice})
    updated = all_documents(app)[0]
    assert updated["name"] == "renamed.pdf"
    assert updated["category_name"] == "Invoice"
    assert updated["validation_status"] == "Needs Attention"           # re-validated

    path = Path(app.config["UPLOAD_FOLDER"]) / document["stored_path"]  # delete
    alice.post(f"/documents/{document['id']}/delete")
    assert all_documents(app) == [] and not path.exists()
    with app.app_context():
        assert repository.get_validation_results(document["id"]) == []
        assert {"upload", "update", "delete"} <= {a["action"] for a in repository.recent_activity()}


def test_search_and_filters(app, alice):
    upload(app, alice, "alpha_report.pdf", make_pdf(["a"]))
    upload(app, alice, "beta.pdf", make_pdf(["b"]), "Invoice")
    owner = all_documents(app)[0]["user_id"]
    with app.app_context():
        def names(**filters):
            return [r["name"] for r in repository.search_documents(owner, **filters)[0]]

        assert names(name="ALPHA") == ["alpha_report.pdf"]
        assert names(name="%") == []                 # wildcard is treated literally
        assert names(name="' OR 1=1 --") == []
        assert names(category_id=category_id(app, "Invoice")) == ["beta.pdf"]
        assert names(status="Valid") == ["alpha_report.pdf"]
        assert names(document_id=2) == ["beta.pdf"]
        assert names(date_from="2000-01-01", date_to="2000-12-31") == []
        assert len(names(date_from="2000-01-01")) == 2


def test_pagination(app, alice):
    for number in range(12):
        upload(app, alice, f"file{number:02d}.pdf", make_pdf([str(number)]))
    assert b"Page 1 of 2" in alice.get("/documents/").data
    second = alice.get("/documents/?page=2").data
    assert b"file00.pdf" in second and b"file11.pdf" not in second
    assert alice.get("/documents/?page=abc").status_code == 200


def test_dashboard_statistics_and_csv(app, alice):
    assert alice.get("/dashboard").status_code == 200  # works with no data
    upload(app, alice, "=cmd.pdf", make_pdf(["a"]))
    upload(app, alice, "bad.pdf", b"%PDF-bad", "Invoice")
    with app.app_context():
        stats = reports.dashboard_stats(None)
    assert (stats["total"], stats["valid"], stats["attention"], stats["last_7_days"]) == (2, 1, 1, 2)
    assert stats["categories"] == {"General": 1, "Invoice": 1}
    assert sum(stats["monthly"]) == 2 and len(stats["months"]) == 6
    assert "'=cmd.pdf" in alice.get("/report.csv").get_data(as_text=True)


def test_rule_matching():
    assert has_keyword("Grand TOTAL: 5", "total")
    assert not has_keyword("totally fine", "total")
    assert has_field("Name: Asha", "name")
    assert not has_field("Name: ______", "Name")
    assert not has_field("Name:\nDate: today", "Name")
    assert not has_field("Date of Birth: 2000", "Date")
