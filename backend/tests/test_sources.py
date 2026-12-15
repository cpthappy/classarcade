"""Quellen: SSRF-Schutz, YouTube-Links, PDF/DOCX/Text-Extraktion."""

from __future__ import annotations

import asyncio
import io
import socket

import pytest

from app.services import sources
from app.services.sources import (
    MAX_UPLOAD_BYTES,
    SourceError,
    extract_docx,
    extract_plain,
    youtube_id,
)


def _fake_dns(ip: str):
    def resolver(host, port, **kwargs):
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (ip, port))]

    return resolver


def test_nur_http_und_https() -> None:
    with pytest.raises(SourceError):
        asyncio.run(sources._assert_public_url("file:///etc/passwd"))
    with pytest.raises(SourceError):
        asyncio.run(sources._assert_public_url("ftp://example.org/datei"))


def test_loopback_und_private_adressen_werden_geblockt(monkeypatch) -> None:
    for address in ["127.0.0.1", "10.0.0.5", "192.168.1.20", "169.254.169.254"]:
        monkeypatch.setattr(socket, "getaddrinfo", _fake_dns(address))
        with pytest.raises(SourceError):
            asyncio.run(sources._assert_public_url("https://intern.example"))


def test_oeffentliche_adresse_ist_erlaubt(monkeypatch) -> None:
    monkeypatch.setattr(socket, "getaddrinfo", _fake_dns("93.184.216.34"))

    asyncio.run(sources._assert_public_url("https://example.org/text"))


def test_youtube_links_werden_erkannt() -> None:
    assert youtube_id("https://www.youtube.com/watch?v=dQw4w9WgXcQ") == "dQw4w9WgXcQ"
    assert youtube_id("https://youtu.be/dQw4w9WgXcQ") == "dQw4w9WgXcQ"
    assert youtube_id("https://www.youtube.com/shorts/dQw4w9WgXcQ") == "dQw4w9WgXcQ"
    assert youtube_id("https://example.org/watch?v=dQw4w9WgXcQ") is None
    assert youtube_id("https://www.youtube.com/watch?v=kurz") is None


def test_zu_grosse_datei_wird_abgelehnt() -> None:
    with pytest.raises(SourceError) as error:
        sources.extract_upload("gross.txt", "text/plain", b"x" * (MAX_UPLOAD_BYTES + 1))

    assert error.value.status_code == 413
    assert error.value.code == "source_too_large"


def test_unbekannter_dateityp() -> None:
    with pytest.raises(SourceError):
        sources.extract_upload("bild.png", "image/png", b"\x89PNG")


def test_textdatei_wird_gelesen() -> None:
    material = extract_plain(b"Photosynthese  braucht\nLicht.")

    assert material.kind == "text"
    assert "Photosynthese braucht Licht." == material.text


def test_docx_wird_gelesen() -> None:
    from docx import Document

    document = Document()
    document.add_paragraph("Photosynthese braucht Licht und Wasser.")
    buffer = io.BytesIO()
    document.save(buffer)

    material = extract_docx(buffer.getvalue())

    assert material.kind == "docx"
    assert "Photosynthese" in material.text


def test_pdf_ohne_textebene_wird_abgelehnt() -> None:
    from pypdf import PdfWriter

    writer = PdfWriter()
    writer.add_blank_page(width=200, height=200)
    buffer = io.BytesIO()
    writer.write(buffer)

    with pytest.raises(SourceError):
        sources.extract_pdf(buffer.getvalue())
