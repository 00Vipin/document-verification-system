CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    username      TEXT NOT NULL UNIQUE COLLATE NOCASE,
    email         TEXT NOT NULL UNIQUE COLLATE NOCASE,
    password_hash TEXT NOT NULL,
    role          TEXT NOT NULL DEFAULT 'user' CHECK (role IN ('user', 'admin')),
    is_active     INTEGER NOT NULL DEFAULT 1,
    created_at    TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS categories (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    name              TEXT NOT NULL UNIQUE COLLATE NOCASE,
    required_keywords TEXT NOT NULL DEFAULT '',  -- comma separated
    mandatory_fields  TEXT NOT NULL DEFAULT ''   -- comma separated field labels
);

CREATE TABLE IF NOT EXISTS documents (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id           INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    category_id       INTEGER NOT NULL REFERENCES categories(id),
    name              TEXT NOT NULL,
    stored_path       TEXT NOT NULL UNIQUE,      -- relative to the upload folder
    doc_type          TEXT NOT NULL,             -- PDF, DOCX, JPG, PNG
    file_size         INTEGER NOT NULL,
    sha256            TEXT NOT NULL,
    page_count        INTEGER,
    extracted_text    TEXT NOT NULL DEFAULT '',
    is_readable       INTEGER NOT NULL DEFAULT 1,
    extraction_note   TEXT NOT NULL DEFAULT '',
    validation_status TEXT NOT NULL DEFAULT 'Pending',
    remarks           TEXT NOT NULL DEFAULT '',
    uploaded_at       TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    updated_at        TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);
CREATE INDEX IF NOT EXISTS idx_documents_user ON documents(user_id, uploaded_at);
CREATE INDEX IF NOT EXISTS idx_documents_status ON documents(validation_status);

CREATE TABLE IF NOT EXISTS validation_results (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    document_id  INTEGER NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    check_name   TEXT NOT NULL,
    passed       INTEGER NOT NULL,
    detail       TEXT NOT NULL,
    checked_at   TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS activity_logs (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id    INTEGER REFERENCES users(id) ON DELETE SET NULL,
    action     TEXT NOT NULL,
    detail     TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

INSERT OR IGNORE INTO categories (name, required_keywords, mandatory_fields) VALUES
    ('General', '', ''),
    ('Resume', 'education, skills', 'Name, Email, Phone'),
    ('Invoice', 'invoice, total', 'Invoice Number, Date, Amount'),
    ('Certificate', 'certificate', 'Name, Date'),
    ('Application Form', 'application', 'Name, Date of Birth, Address');
