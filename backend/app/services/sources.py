"""Externe Quellen als Spielgrundlage: Website, YouTube, PDF/Dokument (#33).

Alles, was von außen kommt, ist nicht vertrauenswürdig: URLs werden gegen SSRF
geprüft, Downloads sind in Größe und Zeit begrenzt, Extraktion läuft nur über
Text — nie über ausgeführtes HTML.
"""

from __future__ import annotations

import asyncio
import io
import ipaddress
import re
import socket
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import parse_qs, urljoin, urlparse

import httpx

from app.i18n import DEFAULT_LOCALE, t

MAX_SOURCE_CHARS = 12_000
MAX_UPLOAD_BYTES = 5 * 1024 * 1024
MAX_DOWNLOAD_BYTES = 5 * 1024 * 1024
MAX_REDIRECTS = 3
FETCH_TIMEOUT_SECONDS = 10.0
ALLOWED_CONTENT_TYPES = {"text/html", "application/xhtml+xml", "text/plain"}
REDIRECT_STATUS = {301, 302, 303, 307, 308}
YOUTUBE_HOSTS = {"youtube.com", "www.youtube.com", "m.youtube.com", "youtu.be"}


class SourceError(Exception):
    def __init__(
        self,
        message: str,
        *,
        status_code: int = 422,
        code: str = "source_unreadable",
        key: str | None = None,
        **kwargs: object,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.key = key
        self.kwargs = kwargs


def _err(key: str, /, **kwargs: object) -> SourceError:
    """Quellenfehler mit i18n-Schlüssel; der deutsche Text bleibt Exception-Text."""
    return SourceError(t(key, DEFAULT_LOCALE, **kwargs), key=key, **kwargs)


@dataclass(frozen=True)
class SourceMaterial:
    text: str
    kind: str  # "url" | "youtube" | "pdf" | "docx" | "text"


def _cap(text: str) -> str:
    normalized = re.sub(r"\s+", " ", text).strip()
    return normalized[:MAX_SOURCE_CHARS]


async def _assert_public_url(url: str) -> None:
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"}:
        raise _err("source_scheme_only")
    if parsed.port not in (None, 80, 443):
        raise _err("source_port_only")
    host = parsed.hostname
    if not host:
        raise _err("source_missing_host")

    port = parsed.port or (443 if parsed.scheme == "https" else 80)
    try:
        infos = await asyncio.to_thread(
            socket.getaddrinfo, host, port, type=socket.SOCK_STREAM
        )
    except OSError as exc:
        raise _err("source_unresolvable") from exc

    for info in infos:
        raw = info[4][0].split("%")[0]
        try:
            address = ipaddress.ip_address(raw)
        except ValueError:
            continue
        if not address.is_global:
            raise _err("source_private_address")


async def _fetch_url(url: str) -> str:
    headers = {"User-Agent": "ClassArcade/1.0 (+https://playclassarcade.com)"}
    current = url
    async with httpx.AsyncClient(
        timeout=FETCH_TIMEOUT_SECONDS, follow_redirects=False
    ) as client:
        for _ in range(MAX_REDIRECTS + 1):
            await _assert_public_url(current)
            try:
                async with client.stream("GET", current, headers=headers) as response:
                    if response.status_code in REDIRECT_STATUS:
                        location = response.headers.get("location")
                        if not location:
                            raise _err("source_redirect_without_target")
                        current = urljoin(current, location)
                        continue
                    if response.status_code >= 400:
                        raise _err("source_status", status=response.status_code)
                    content_type = (
                        (response.headers.get("content-type") or "")
                        .split(";")[0]
                        .strip()
                        .lower()
                    )
                    if content_type not in ALLOWED_CONTENT_TYPES:
                        raise _err("source_not_text")

                    chunks: list[bytes] = []
                    total = 0
                    async for chunk in response.aiter_bytes():
                        total += len(chunk)
                        if total > MAX_DOWNLOAD_BYTES:
                            raise SourceError(
                                t("source_too_large", DEFAULT_LOCALE),
                                status_code=413,
                                code="source_too_large",
                                key="source_too_large",
                            )
                        chunks.append(chunk)
                    encoding = response.charset_encoding or "utf-8"
                    return b"".join(chunks).decode(encoding, errors="replace")
            except httpx.HTTPError as exc:
                raise _err("source_unreachable") from exc
    raise _err("source_too_many_redirects")


async def extract_url(url: str) -> SourceMaterial:
    html = await _fetch_url(url)
    import trafilatura  # schwerer Import, nur wenn gebraucht

    text = trafilatura.extract(html, include_comments=False, include_tables=True)
    if not text or not text.strip():
        raise _err("source_no_text")
    return SourceMaterial(text=_cap(text), kind="url")


def youtube_id(url: str) -> str | None:
    parsed = urlparse(url)
    host = (parsed.hostname or "").lower()
    if host not in YOUTUBE_HOSTS:
        return None
    if host == "youtu.be":
        candidate = parsed.path.lstrip("/").split("/")[0]
    elif parsed.path == "/watch":
        candidate = (parse_qs(parsed.query).get("v") or [""])[0]
    else:
        match = re.match(r"/(?:shorts|embed|live)/([A-Za-z0-9_-]+)", parsed.path)
        candidate = match.group(1) if match else ""
    return candidate if re.fullmatch(r"[A-Za-z0-9_-]{6,}", candidate) else None


def _transcript_text(video_id: str) -> str:
    from youtube_transcript_api import YouTubeTranscriptApi

    api = YouTubeTranscriptApi()
    try:
        if hasattr(api, "fetch"):
            snippets = api.fetch(video_id, languages=["de", "en"])
            texts = [getattr(snippet, "text", "") for snippet in snippets]
        else:  # ältere API-Version
            snippets = api.get_transcript(video_id, languages=["de", "en"])
            texts = [snippet.get("text", "") for snippet in snippets]
    except Exception as exc:
        raise _err("source_no_transcript") from exc
    return " ".join(texts)


async def extract_youtube(url: str) -> SourceMaterial:
    video_id = youtube_id(url)
    if not video_id:
        raise _err("source_invalid_youtube")
    text = await asyncio.to_thread(_transcript_text, video_id)
    if not text.strip():
        raise _err("source_transcript_empty")
    return SourceMaterial(text=_cap(text), kind="youtube")


def extract_pdf(data: bytes) -> SourceMaterial:
    from pypdf import PdfReader

    try:
        reader = PdfReader(io.BytesIO(data))
        pages = [page.extract_text() or "" for page in reader.pages[:30]]
    except Exception as exc:
        raise _err("source_pdf_unreadable") from exc
    text = "\n".join(pages)
    if not text.strip():
        raise _err("source_pdf_no_text")
    return SourceMaterial(text=_cap(text), kind="pdf")


def extract_docx(data: bytes) -> SourceMaterial:
    from docx import Document

    try:
        document = Document(io.BytesIO(data))
        text = "\n".join(paragraph.text for paragraph in document.paragraphs)
    except Exception as exc:
        raise _err("source_doc_unreadable") from exc
    if not text.strip():
        raise _err("source_doc_no_text")
    return SourceMaterial(text=_cap(text), kind="docx")


def extract_plain(data: bytes) -> SourceMaterial:
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        text = data.decode("latin-1", errors="replace")
    if not text.strip():
        raise _err("source_file_empty")
    return SourceMaterial(text=_cap(text), kind="text")


def extract_upload(
    filename: str,
    content_type: str,
    data: bytes,
) -> SourceMaterial:
    if len(data) > MAX_UPLOAD_BYTES:
        raise SourceError(
            t("source_file_too_large", DEFAULT_LOCALE),
            status_code=413,
            code="source_too_large",
            key="source_file_too_large",
        )
    if not data:
        raise _err("source_file_empty")

    suffix = Path(filename or "").suffix.lower()
    if suffix == ".pdf" or content_type == "application/pdf":
        return extract_pdf(data)
    if suffix == ".docx" or content_type in {
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    }:
        return extract_docx(data)
    if suffix in {".txt", ".md"} or content_type.startswith("text/"):
        return extract_plain(data)
    raise _err("source_file_type")
