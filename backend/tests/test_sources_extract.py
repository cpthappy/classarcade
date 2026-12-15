"""Quellen-Extraktion: Website, YouTube, Dateien und ihre Fehlerpfade."""

from __future__ import annotations

import asyncio
import io
import socket
import sys
from types import SimpleNamespace

import pytest

from app.services import sources
from app.services.sources import SourceError, extract_url, extract_youtube


class FakeResponse:
    def __init__(self, status_code=200, headers=None, chunks=None, body=b"hallo"):
        self.status_code = status_code
        self.headers = headers or {"content-type": "text/html; charset=utf-8"}
        self.charset_encoding = "utf-8"
        self._chunks = chunks if chunks is not None else [body]

    async def aiter_bytes(self):
        for chunk in self._chunks:
            yield chunk


class FakeClient:
    def __init__(self, responses):
        self._responses = list(responses)
        self.calls: list[str] = []

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return False

    def stream(self, method, url, headers=None):
        self.calls.append(url)
        response = self._responses.pop(0)

        class Context:
            async def __aenter__(self_inner):
                return response

            async def __aexit__(self_inner, *args):
                return False

        return Context()


def _patch_fetch(monkeypatch: pytest.MonkeyPatch, responses) -> FakeClient:
    client = FakeClient(responses)
    monkeypatch.setattr(sources.httpx, "AsyncClient", lambda **kwargs: client)

    async def allow(url: str) -> None:
        return None

    monkeypatch.setattr(sources, "_assert_public_url", allow)
    return client


def test_fetch_url_liest_text(monkeypatch: pytest.MonkeyPatch) -> None:
    _patch_fetch(monkeypatch, [FakeResponse(body=b"<html>Hallo Welt</html>")])

    text = asyncio.run(sources._fetch_url("https://example.org/seite"))

    assert "Hallo Welt" in text


def test_fetch_url_folgt_weiterleitung(monkeypatch: pytest.MonkeyPatch) -> None:
    client = _patch_fetch(
        monkeypatch,
        [
            FakeResponse(302, headers={"location": "/ziel"}),
            FakeResponse(body=b"Ziel"),
        ],
    )

    text = asyncio.run(sources._fetch_url("https://example.org/start"))

    assert text == "Ziel"
    assert client.calls == ["https://example.org/start", "https://example.org/ziel"]


def test_fetch_url_zu_viele_weiterleitungen(monkeypatch: pytest.MonkeyPatch) -> None:
    _patch_fetch(
        monkeypatch,
        [FakeResponse(302, headers={"location": "/weiter"}) for _ in range(4)],
    )

    with pytest.raises(SourceError, match="Weiterleitungen"):
        asyncio.run(sources._fetch_url("https://example.org/start"))


def test_fetch_url_http_fehler(monkeypatch: pytest.MonkeyPatch) -> None:
    _patch_fetch(monkeypatch, [FakeResponse(404)])

    with pytest.raises(SourceError, match="404"):
        asyncio.run(sources._fetch_url("https://example.org/fehlt"))


def test_fetch_url_lehnt_binaerinhalt_ab(monkeypatch: pytest.MonkeyPatch) -> None:
    _patch_fetch(
        monkeypatch,
        [FakeResponse(headers={"content-type": "image/png"})],
    )

    with pytest.raises(SourceError, match="kein Text"):
        asyncio.run(sources._fetch_url("https://example.org/bild.png"))


def test_fetch_url_zu_gross(monkeypatch: pytest.MonkeyPatch) -> None:
    _patch_fetch(monkeypatch, [FakeResponse(chunks=[b"x" * 20])])
    monkeypatch.setattr(sources, "MAX_DOWNLOAD_BYTES", 10)

    with pytest.raises(SourceError) as error:
        asyncio.run(sources._fetch_url("https://example.org/gross"))

    assert error.value.status_code == 413
    assert error.value.code == "source_too_large"


def test_fetch_url_netzwerkfehler(monkeypatch: pytest.MonkeyPatch) -> None:
    class BrokenClient:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

        def stream(self, *args, **kwargs):
            raise sources.httpx.ConnectError("kaputt")

    monkeypatch.setattr(sources.httpx, "AsyncClient", lambda **kwargs: BrokenClient())

    async def allow(url: str) -> None:
        return None

    monkeypatch.setattr(sources, "_assert_public_url", allow)

    with pytest.raises(SourceError, match="nicht erreichbar"):
        asyncio.run(sources._fetch_url("https://example.org/kaputt"))


def test_fetch_url_prueft_jede_weiterleitung(monkeypatch: pytest.MonkeyPatch) -> None:
    _patch_fetch(
        monkeypatch,
        [
            FakeResponse(302, headers={"location": "http://intern.example/geheim"}),
            FakeResponse(body=b"darf nicht"),
        ],
    )
    seen: list[str] = []

    async def check(url: str) -> None:
        seen.append(url)
        if "intern" in url:
            raise SourceError("Private oder reservierte Adressen sind nicht erlaubt.")

    monkeypatch.setattr(sources, "_assert_public_url", check)

    with pytest.raises(SourceError, match="Private"):
        asyncio.run(sources._fetch_url("https://example.org/start"))
    assert len(seen) == 2


def test_extract_url_nutzt_trafilatura(monkeypatch: pytest.MonkeyPatch) -> None:
    import trafilatura

    _patch_fetch(monkeypatch, [FakeResponse(body=b"<html>Text</html>")])
    monkeypatch.setattr(trafilatura, "extract", lambda html, **kwargs: "  Haupttext  ")

    material = asyncio.run(extract_url("https://example.org/artikel"))

    assert material.kind == "url"
    assert material.text == "Haupttext"


def test_extract_url_ohne_text(monkeypatch: pytest.MonkeyPatch) -> None:
    import trafilatura

    _patch_fetch(monkeypatch, [FakeResponse(body=b"<html></html>")])
    monkeypatch.setattr(trafilatura, "extract", lambda html, **kwargs: None)

    with pytest.raises(SourceError, match="kein lesbarer Text"):
        asyncio.run(extract_url("https://example.org/leer"))


def test_extract_youtube(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sources, "_transcript_text", lambda video_id: "Hallo Welt")

    material = asyncio.run(extract_youtube("https://youtu.be/dQw4w9WgXcQ"))

    assert material.kind == "youtube"
    assert material.text == "Hallo Welt"


def test_extract_youtube_ungueltiger_link() -> None:
    with pytest.raises(SourceError, match="kein gültiger"):
        asyncio.run(extract_youtube("https://example.org/video"))


def test_extract_youtube_leeres_transkript(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sources, "_transcript_text", lambda video_id: "   ")

    with pytest.raises(SourceError, match="leer"):
        asyncio.run(extract_youtube("https://youtu.be/dQw4w9WgXcQ"))


def test_transcript_text_mit_fetch_api(monkeypatch: pytest.MonkeyPatch) -> None:
    class FakeApi:
        def fetch(self, video_id, languages=None):
            assert languages == ["de", "en"]
            return [SimpleNamespace(text="Hallo"), SimpleNamespace(text="Welt")]

    fake_module = SimpleNamespace(YouTubeTranscriptApi=FakeApi)
    monkeypatch.setitem(sys.modules, "youtube_transcript_api", fake_module)

    assert sources._transcript_text("dQw4w9WgXcQ") == "Hallo Welt"


def test_transcript_text_mit_alter_api(monkeypatch: pytest.MonkeyPatch) -> None:
    class OldApi:
        def get_transcript(self, video_id, languages=None):
            return [{"text": "Alt"}, {"text": "aber gut"}]

    fake_module = SimpleNamespace(YouTubeTranscriptApi=OldApi)
    monkeypatch.setitem(sys.modules, "youtube_transcript_api", fake_module)

    assert sources._transcript_text("dQw4w9WgXcQ") == "Alt aber gut"


def test_transcript_text_meldet_fehler(monkeypatch: pytest.MonkeyPatch) -> None:
    class FailingApi:
        def fetch(self, video_id, languages=None):
            raise RuntimeError("disabled")

    fake_module = SimpleNamespace(YouTubeTranscriptApi=FailingApi)
    monkeypatch.setitem(sys.modules, "youtube_transcript_api", fake_module)

    with pytest.raises(SourceError, match="kein Transkript"):
        sources._transcript_text("dQw4w9WgXcQ")


def test_upload_docx_und_markdown() -> None:
    from docx import Document

    document = Document()
    document.add_paragraph("Fotosynthese braucht Licht.")
    buffer = io.BytesIO()
    document.save(buffer)

    docx_material = sources.extract_upload(
        "blatt.docx",
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        buffer.getvalue(),
    )
    md_material = sources.extract_upload("notizen.md", "text/markdown", b"# Titel\nText")

    assert docx_material.kind == "docx"
    assert "Fotosynthese" in docx_material.text
    assert md_material.kind == "text"


def test_upload_leer_und_kaputt() -> None:
    with pytest.raises(SourceError, match="leer"):
        sources.extract_upload("leer.txt", "text/plain", b"")
    with pytest.raises(SourceError, match="nicht lesbar"):
        sources.extract_upload("kaputt.pdf", "application/pdf", b"kein pdf")
    with pytest.raises(SourceError, match="nicht lesbar"):
        sources.extract_upload(
            "kaputt.docx",
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            b"kein docx",
        )


def test_plain_leer_und_latin1() -> None:
    with pytest.raises(SourceError, match="leer"):
        sources.extract_plain(b"   \n")

    material = sources.extract_plain("Grüße".encode("latin-1"))

    assert "Gr" in material.text


def test_ssrf_blockt_ipv6_loopback_und_link_local(monkeypatch) -> None:
    def resolver(address):
        return lambda host, port, **kwargs: [
            (socket.AF_INET6, socket.SOCK_STREAM, 6, "", (address, port, 0, 0))
        ]

    for address in ["::1", "fe80::1", "fc00::1"]:
        monkeypatch.setattr(socket, "getaddrinfo", resolver(address))
        with pytest.raises(SourceError):
            asyncio.run(sources._assert_public_url("https://beispiel.example"))


def test_ssrf_blockt_fremde_ports() -> None:
    with pytest.raises(SourceError, match="Port"):
        asyncio.run(sources._assert_public_url("https://example.org:8080/"))


def test_ssrf_blockt_ohne_host() -> None:
    with pytest.raises(SourceError):
        asyncio.run(sources._assert_public_url("https:///ohne-host"))
