"""Bild-Upload für Fragen: Prüfung und Typerkennung (#56)."""

from __future__ import annotations

MAX_IMAGE_BYTES = 2 * 1024 * 1024


def detect_image_type(data: bytes) -> str | None:
    """Erkennt JPEG, PNG oder WebP anhand der Magic Bytes (nie SVG)."""
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    return None
