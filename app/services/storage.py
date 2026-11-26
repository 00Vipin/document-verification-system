"""Upload checks and file management on disk."""
import hashlib
import logging
import uuid
from pathlib import Path

from werkzeug.datastructures import FileStorage

log = logging.getLogger(__name__)

# Leading bytes each format must start with, so a renamed file is rejected.
SIGNATURES = {
    "pdf": b"%PDF-",
    "docx": b"PK\x03\x04",
    "jpg": b"\xff\xd8\xff",
    "jpeg": b"\xff\xd8\xff",
    "png": b"\x89PNG\r\n\x1a\n",
}


class UploadError(ValueError):
    """Raised when an uploaded file is not acceptable. The message is safe to show."""


def get_extension(filename: str) -> str:
    return Path(filename).suffix.lower().lstrip(".")


def clean_display_name(filename: str) -> str:
    """Strip directories and control characters; keep spaces and non-English letters."""
    name = filename.replace("\\", "/").split("/")[-1]
    name = "".join(ch for ch in name if ch.isprintable()).strip().lstrip(".")
    if len(name) > 120:
        suffix = Path(name).suffix[:10]
        name = name[: 120 - len(suffix)] + suffix
    return name


def validate_upload(file: FileStorage | None, allowed: set, max_size: int):
    """Return (display name, extension, content) or raise UploadError."""
    if file is None or not file.filename:
        raise UploadError("Choose a file to upload.")
    name = clean_display_name(file.filename)
    extension = get_extension(name)
    if extension not in allowed:
        raise UploadError(f"File type not allowed. Use: {', '.join(sorted(allowed)).upper()}.")
    content = file.stream.read(max_size + 1)
    if len(content) > max_size:
        raise UploadError(f"File is larger than the {max_size // (1024 * 1024)} MB limit.")
    if not content:
        raise UploadError("The file is empty (0 bytes).")
    # A damaged file is still accepted (and flagged later); a disguised one is not.
    for other, signature in SIGNATURES.items():
        if content.startswith(signature) and signature != SIGNATURES[extension]:
            raise UploadError(f"File content does not match the .{extension} extension.")
    return name, extension, content


def save_file(root: str, user_id: int, extension: str, content: bytes) -> str:
    """Save as <root>/user_<id>/<type>/<random>.<ext> and return the relative path."""
    folder = "jpg" if extension == "jpeg" else extension
    relative = Path(f"user_{user_id}") / folder / f"{uuid.uuid4().hex}.{extension}"
    target = resolve_path(root, str(relative))
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(content)
    return relative.as_posix()


def resolve_path(root: str, relative: str) -> Path:
    """Turn a stored path into an absolute one, refusing anything outside the root."""
    base = Path(root).resolve()
    target = (base / relative).resolve()
    if not target.is_relative_to(base):
        raise UploadError("Invalid file path.")
    return target


def delete_file(root: str, relative: str) -> None:
    try:
        resolve_path(root, relative).unlink(missing_ok=True)
    except OSError:
        log.exception("Could not delete %s", relative)


def file_hash(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()
