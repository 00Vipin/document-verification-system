"""Valid/invalid uploads, duplicates, large, empty and corrupted files, missing information."""
from pathlib import Path

import pytest

from scripts.make_samples import make_docx, make_image, make_pdf
from tests.conftest import all_documents, upload

INVOICE = ["Invoice Number: INV-1", "Date: 2026-11-01", "Amount: 10", "Total: 10"]


@pytest.mark.parametrize("filename, content, doc_type", [
    ("a.pdf", make_pdf(["hello"]), "PDF"),
    ("a.docx", make_docx(["hello"]), "DOCX"),
    ("a.png", make_image(["hello"], "PNG"), "PNG"),
    ("a.JPG", make_image(["hello"], "JPEG"), "JPG"),
    ("a.jpeg", make_image(["hello"], "JPEG"), "JPG"),
])
def test_supported_formats(app, alice, filename, content, doc_type):
    assert upload(app, alice, filename, content).status_code == 302
    document = all_documents(app)[0]
    assert document["doc_type"] == doc_type
    assert document["file_size"] == len(content)
    assert (Path(app.config["UPLOAD_FOLDER"]) / document["stored_path"]).is_file()


@pytest.mark.parametrize("filename, content, message", [
    ("virus.exe", b"MZ123", b"File type not allowed"),
    ("noextension", b"data", b"File type not allowed"),
    ("empty.pdf", b"", b"empty"),
    ("fake.pdf", make_image(["x"], "PNG"), b"does not match"),
])
def test_rejected_uploads(app, alice, filename, content, message):
    response = upload(app, alice, filename, content)
    assert message in response.data
    assert all_documents(app) == []


def test_file_over_limit_is_rejected(app, alice):
    content = b"%PDF-" + b"0" * app.config["MAX_FILE_SIZE"]
    assert b"larger than" in upload(app, alice, "big.pdf", content).data
    assert all_documents(app) == []


def test_request_over_hard_limit_gives_413(app, alice):
    content = b"0" * (app.config["MAX_CONTENT_LENGTH"] + 1)
    assert upload(app, alice, "huge.pdf", content).status_code == 413


def test_duplicate_filenames_are_stored_separately(app, alice):
    upload(app, alice, "same.pdf", make_pdf(["one"]))
    upload(app, alice, "same.pdf", make_pdf(["two"]))
    first, second = all_documents(app)
    assert first["name"] == second["name"] == "same.pdf"
    assert first["stored_path"] != second["stored_path"]


def test_identical_content_gives_warning(app, alice):
    content = make_pdf(["same"])
    upload(app, alice, "one.pdf", content)
    response = upload(app, alice, "two.pdf", content)
    assert b"identical content" in alice.get(response.location).data


def test_path_in_filename_is_removed(app, alice):
    upload(app, alice, "../../etc/passwd.pdf", make_pdf(["x"]))
    assert all_documents(app)[0]["name"] == "passwd.pdf"


@pytest.mark.parametrize("filename, content", [
    ("broken.pdf", b"%PDF-1.4 broken"),
    ("broken.docx", b"PK\x03\x04 broken"),
    ("broken.png", b"\x89PNG\r\n\x1a\n broken"),
    ("broken.jpg", b"not an image at all"),
])
def test_corrupted_files_are_invalid(app, alice, filename, content):
    upload(app, alice, filename, content)
    assert all_documents(app)[0]["validation_status"] == "Invalid"


def test_empty_document_needs_attention(app, alice):
    upload(app, alice, "blank.docx", make_docx([]))
    document = all_documents(app)[0]
    assert document["validation_status"] == "Needs Attention"
    assert "not empty" in document["remarks"]


def test_complete_invoice_is_valid(app, alice):
    upload(app, alice, "inv.pdf", make_pdf(INVOICE), "Invoice")
    assert all_documents(app)[0]["validation_status"] == "Valid"


def test_missing_information_is_flagged(app, alice):
    upload(app, alice, "inv.pdf", make_pdf(["Invoice Number: 1", "Amount:", "Total: 5"]), "Invoice")
    document = all_documents(app)[0]
    assert document["validation_status"] == "Needs Attention"
    assert "Field: Date" in document["remarks"] and "Field: Amount" in document["remarks"]
