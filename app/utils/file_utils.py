"""Security-conscious file validation, naming, and path-traversal guards."""

from __future__ import annotations

import re
from pathlib import Path

from app.core.exceptions import DocumentValidationError

ALLOWED_EXTENSIONS: dict[str, set[str]] = {
    ".pdf": {"application/pdf", "application/x-pdf", "application/octet-stream"},
    ".png": {"image/png", "application/octet-stream"},
    ".jpg": {"image/jpeg", "image/jpg", "application/octet-stream"},
    ".jpeg": {"image/jpeg", "image/jpg", "application/octet-stream"},
}

EXTENSION_TO_CANONICAL_MIME: dict[str, str] = {
    ".pdf": "application/pdf",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
}

MAGIC_SIGNATURES: dict[str, tuple[bytes, ...]] = {
    ".pdf": (b"%PDF-",),
    ".png": (b"\x89PNG\r\n\x1a\n",),
    ".jpg": (b"\xff\xd8\xff",),
    ".jpeg": (b"\xff\xd8\xff",),
}

_SAFE_STEM_RE = re.compile(r"[^A-Za-z0-9._-]+")


def sanitize_filename(filename: str) -> str:
    """Return a safe basename stripped of directory components and unsafe characters."""
    if not filename:
        raise DocumentValidationError("Filename cannot be empty.")

    # Reject explicit traversal indicators before stripping directory parts
    base_name = Path(filename.replace("\\", "/")).name
    if not base_name or base_name in {".", ".."}:
        raise DocumentValidationError("Invalid filename.")

    stem = Path(base_name).stem
    ext = Path(base_name).suffix.lower()
    safe_stem = _SAFE_STEM_RE.sub("_", stem).strip("._-") or "document"
    safe_stem = safe_stem[:80]
    return f"{safe_stem}{ext}"


def validate_file_type(
    filename: str,
    content_type: str | None,
    file_bytes: bytes,
) -> tuple[str, str]:
    """Validate extension, declared MIME type, and leading magic bytes.

    Returns a tuple of ``(extension, canonical_mime_type)``.
    """
    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        allowed = ", ".join(sorted(ALLOWED_EXTENSIONS))
        raise DocumentValidationError(
            f"Unsupported file extension '{ext or 'none'}'. Allowed: {allowed}.",
            status_code=415,
        )

    declared_mime = (content_type or "").split(";")[0].strip().lower()
    if declared_mime and declared_mime not in ALLOWED_EXTENSIONS[ext]:
        raise DocumentValidationError(
            f"MIME type '{declared_mime}' does not match file extension '{ext}'.",
            status_code=415,
        )

    if not file_bytes:
        raise DocumentValidationError("Uploaded file is empty.", status_code=400)

    signatures = MAGIC_SIGNATURES[ext]
    if not any(file_bytes.startswith(sig) for sig in signatures):
        raise DocumentValidationError(
            f"File contents do not match expected signature for '{ext}'.",
            status_code=400,
        )

    return ext, EXTENSION_TO_CANONICAL_MIME[ext]


def ensure_within_directory(base_dir: Path, target_path: Path) -> Path:
    """Resolve ``target_path`` and verify it remains strictly inside ``base_dir``."""
    resolved_base = base_dir.resolve()
    resolved_target = target_path.resolve()
    try:
        resolved_target.relative_to(resolved_base)
    except ValueError as exc:
        raise DocumentValidationError(
            "Invalid file path detected (path traversal blocked).",
            status_code=400,
        ) from exc
    return resolved_target
