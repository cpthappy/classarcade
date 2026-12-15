"""SVG-Sanitizer: erlaubt Diagramme, blockt Code und externe Referenzen."""

from __future__ import annotations

import pytest

from schemas.svg import MAX_SVG_CHARS, sanitize_svg

VALID = (
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100">'
    '<rect x="10" y="10" width="40" height="40" fill="#2a3fd0"/>'
    '<text x="60" y="30" font-size="12">A</text>'
    "</svg>"
)


def test_gueltiges_svg_bleibt_erhalten() -> None:
    cleaned = sanitize_svg(VALID)

    assert "<rect" in cleaned
    assert "<text" in cleaned
    assert 'fill="#2a3fd0"' in cleaned


def test_event_handler_werden_entfernt() -> None:
    svg = VALID.replace("<rect", '<rect onload="alert(1)"')

    cleaned = sanitize_svg(svg)

    assert "onload" not in cleaned


def test_script_wird_abgelehnt() -> None:
    with pytest.raises(ValueError):
        sanitize_svg(VALID.replace("</svg>", "<script>alert(1)</script></svg>"))


def test_foreign_object_wird_abgelehnt() -> None:
    with pytest.raises(ValueError):
        sanitize_svg(
            VALID.replace("</svg>", "<foreignObject></foreignObject></svg>")
        )


def test_externe_referenz_wird_abgelehnt() -> None:
    with pytest.raises(ValueError):
        sanitize_svg(VALID.replace("</svg>", '<image href="https://example.org/x.png"/></svg>'))


def test_ungueltiges_xml_wird_abgelehnt() -> None:
    with pytest.raises(ValueError):
        sanitize_svg("<svg><rect></svg>")


def test_wurzel_muss_svg_sein() -> None:
    with pytest.raises(ValueError):
        sanitize_svg("<div>kein svg</div>")


def test_zu_grosses_svg_wird_abgelehnt() -> None:
    svg = f'<svg xmlns="http://www.w3.org/2000/svg"><desc>{"x" * MAX_SVG_CHARS}</desc></svg>'

    with pytest.raises(ValueError):
        sanitize_svg(svg)
