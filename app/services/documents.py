"""Document workflow: ties storage, extraction, validation and the database together."""
import logging

from flask import current_app

from .. import repository
from . import extraction, storage, validation

log = logging.getLogger(__name__)


def upload(user_id: int, file, category_id: int):
    """Process one upload. Return (document id, name of an identical earlier file or None)."""
    config = current_app.config
    category = repository.get_category(category_id) if category_id else None
    if category is None:
        raise storage.UploadError("Choose a category.")
    name, extension, content = storage.validate_upload(
        file, config["ALLOWED_EXTENSIONS"], config["MAX_FILE_SIZE"])
    digest = storage.file_hash(content)
    duplicate = repository.find_by_hash(user_id, digest)
    info = extraction.extract(content, extension)

    stored_path = storage.save_file(config["UPLOAD_FOLDER"], user_id, extension, content)
    try:
        document_id = repository.create_document(
            user_id=user_id, category_id=category_id, name=name, stored_path=stored_path,
            doc_type="JPG" if extension == "jpeg" else extension.upper(),
            file_size=len(content), sha256=digest, page_count=info.page_count,
            extracted_text=info.text, is_readable=int(info.is_readable), extraction_note=info.note)
    except Exception:
        storage.delete_file(config["UPLOAD_FOLDER"], stored_path)  # no orphan files
        raise
    run_validation(document_id)
    repository.log_activity(user_id, "upload", f"#{document_id} {name}")
    return document_id, duplicate["name"] if duplicate else None


def run_validation(document_id: int) -> str:
    document = repository.get_document(document_id)
    category = repository.get_category(document["category_id"])
    status, checks, remarks = validation.validate(
        document["extracted_text"], bool(document["is_readable"]), document["extraction_note"],
        category["required_keywords"], category["mandatory_fields"])
    repository.replace_validation_results(document_id, checks)
    repository.update_document(document_id, validation_status=status, remarks=remarks)
    return status


def rename(document, new_name: str) -> str:
    """Change the display name. The extension is fixed and the stored file is untouched."""
    new_name = storage.clean_display_name(new_name)
    if not new_name:
        raise storage.UploadError("Enter a name.")
    extension = storage.get_extension(document["name"])
    if storage.get_extension(new_name) != extension:
        new_name = f"{new_name[:110]}.{extension}"
    repository.update_document(document["id"], name=new_name)
    return new_name


def delete(document) -> None:
    repository.delete_document(document["id"])
    storage.delete_file(current_app.config["UPLOAD_FOLDER"], document["stored_path"])
