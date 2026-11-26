"""Rule-based checks. This does NOT prove that a document is authentic."""
import re
from dataclasses import dataclass

VALID, ATTENTION, INVALID, PENDING = "Valid", "Needs Attention", "Invalid", "Pending"
STATUSES = (VALID, ATTENTION, INVALID, PENDING)


@dataclass
class Check:
    name: str
    passed: bool
    detail: str


def split_rules(value: str) -> list:
    return [item.strip() for item in value.split(",") if item.strip()]


def has_keyword(text: str, keyword: str) -> bool:
    """Whole-word match, case-insensitive ('total' does not match 'totally')."""
    return re.search(rf"(?<!\w){re.escape(keyword)}(?!\w)", text, re.IGNORECASE) is not None


def has_field(text: str, label: str) -> bool:
    """A field is present when its label starts a line and has a value after ':' or '-'."""
    pattern = rf"^[ \t]*{re.escape(label)}[ \t]*[:\-][ \t]*(.*)$"
    for match in re.finditer(pattern, text, re.IGNORECASE | re.MULTILINE):
        value = match.group(1).strip()
        if value.strip("_.- "):  # '______' is a blank form line, not a value
            return True
    return False


def validate(text: str, is_readable: bool, note: str, keywords: str, fields: str):
    """Return (status, list of checks, remarks)."""
    checks = [Check("File is readable", is_readable,
                    "File opened successfully." if is_readable else note)]
    if not is_readable:
        return INVALID, checks, note

    has_text = bool(text.strip())
    checks.append(Check("Document is not empty", has_text,
                        "Text content found." if has_text else f"No text could be extracted. {note}".strip()))

    for keyword in split_rules(keywords):
        found = has_keyword(text, keyword)
        checks.append(Check(f"Keyword: {keyword}", found, "Found." if found else "Required keyword missing."))
    for label in split_rules(fields):
        found = has_field(text, label)
        checks.append(Check(f"Field: {label}", found,
                            "Present." if found else "Mandatory field missing or blank."))

    failed = [c.name for c in checks if not c.passed]
    if not failed:
        return VALID, checks, "All checks passed."
    return ATTENTION, checks, "Failed: " + "; ".join(failed)
