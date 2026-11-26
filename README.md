# DocVerify: Automated Document Verification and Management System

A Flask web application to upload, organise, validate, search and manage PDF, DOCX, JPG and PNG documents.

> Validation is a rule-based check. It does **not** authenticate a document.

## Setup

Needs Python 3.10 or newer.

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python manage.py init-db
python manage.py create-admin admin admin@example.com
python run.py                      # open http://127.0.0.1:5000
```

Optional OCR for images: install [Tesseract](https://github.com/tesseract-ocr/tesseract) and make sure
`tesseract` is on your PATH. Without it, images upload normally but are marked "Needs Attention".

## Database setup

SQLite needs no server. `python manage.py init-db` creates `instance/docverify.db` from `app/schema.sql`
and adds the default categories. To reset everything, stop the app and delete the `instance/` folder.

| Table | Holds |
|---|---|
| users | accounts, password hashes, role, active flag |
| categories | category name, required keywords, mandatory fields |
| documents | owner, category, name, type, size, hash, location, text, status, remarks, dates |
| validation_results | one row for each check of each document |
| activity_logs | user actions |

## Features

- Registration, login, logout, hashed passwords, 30-minute sessions, CSRF protection, login throttling
- Upload with extension, content-signature and size (5 MB) checks; random stored filenames
- Rename, re-categorise, download and delete; users see only their own documents
- Text and file information extraction; optional OCR
- QR code for each document, linking to its page (login and ownership still required)
- Rules per category: required keywords and mandatory `Label: value` fields
- Search by name, ID, category, status and date, with pagination
- Dashboard with charts, plus CSV report
- Administrator pages: all documents, users, categories, activity log

## Validation statuses

| Status | Meaning |
|---|---|
| Valid | every check passed |
| Needs Attention | readable, but empty, or a keyword or field is missing |
| Invalid | corrupted, password protected or unsafe to open |
| Pending | not yet checked |

## Project layout

```
app/
  blueprints/   web routes (auth, documents, dashboard, admin)
  services/     storage, extraction, validation, documents, reports
  templates/    HTML pages
  static/       Bootstrap, Chart.js (bundled, so the app works offline)
  repository.py all SQL
  security.py   sessions, CSRF, access control
  schema.sql    database tables
config.py  run.py  manage.py
tests/  sample_documents/  scripts/  docs/screenshots/
```

## Tests

```bash
python -m pytest
```

## Sample documents

`sample_documents/` contains fictional data only. Regenerate with `python scripts/make_samples.py`.

| File | Upload with category | Expected status |
|---|---|---|
| invoice_valid.pdf | Invoice | Valid |
| invoice_missing_fields.pdf | Invoice | Needs Attention |
| resume_valid.docx | Resume | Valid |
| certificate.png | Certificate | Valid (with OCR) |
| application_form.jpg | Application Form | Valid (with OCR) |
| empty_document.docx | General | Needs Attention |
| corrupted_file.pdf | General | Invalid |

## Screenshots

![Dashboard](docs/screenshots/06_dashboard.png)
![Validation result](docs/screenshots/04_validation_result.png)
![Search](docs/screenshots/05_search.png)

## Limitations

- QR codes use the address you opened the app with. A code made on `127.0.0.1` will not work from a phone.
- Intended for local or classroom use. `run.py` starts Flask's development server; for deployment use a
  production WSGI server behind HTTPS and set `HTTPS_ONLY=1`.
- Scanned PDFs are not OCR-processed (only JPG and PNG images are).
- Files are not scanned for malware or encrypted at rest.
- The login throttle is kept in memory and resets when the app restarts.
- No password reset.
