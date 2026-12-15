"""SVG aus Modellausgaben: strikte Allowlist statt „wird schon passen".

Das Modell liefert SVG als Text. Der Server bereinigt es, bevor es an den Browser
geht: keine Skripte, keine externen Referenzen, keine Event-Handler. Alles andere
wird abgelehnt oder entfernt — ein Diagramm ist Inhalt, kein Programm.
"""

from __future__ import annotations

from xml.etree import ElementTree as ET

from defusedxml import ElementTree as DefusedET

SVG_NS = "http://www.w3.org/2000/svg"
MAX_SVG_CHARS = 20_000
MAX_DEPTH = 20

ALLOWED_TAGS = {
    "svg",
    "g",
    "path",
    "rect",
    "circle",
    "ellipse",
    "line",
    "polyline",
    "polygon",
    "text",
    "tspan",
    "title",
    "desc",
    "defs",
    "marker",
}

ALLOWED_ATTRIBUTES = {
    "viewBox",
    "width",
    "height",
    "x",
    "y",
    "x1",
    "y1",
    "x2",
    "y2",
    "cx",
    "cy",
    "r",
    "rx",
    "ry",
    "d",
    "points",
    "fill",
    "fill-opacity",
    "stroke",
    "stroke-width",
    "stroke-opacity",
    "stroke-linecap",
    "stroke-linejoin",
    "stroke-dasharray",
    "font-family",
    "font-size",
    "font-weight",
    "text-anchor",
    "dominant-baseline",
    "transform",
    "opacity",
    "marker-end",
    "marker-start",
    "id",
    "role",
    "aria-label",
}

# Alles, was Code ausführen oder nachladen kann.
FORBIDDEN_TAGS = {
    "script",
    "foreignObject",
    "image",
    "use",
    "a",
    "animate",
    "animateTransform",
    "set",
    "style",
    "iframe",
    "object",
    "embed",
    "audio",
    "video",
}


def _local(name: str) -> str:
    return name.rsplit("}", 1)[-1]


def _clean(element: ET.Element, depth: int = 0) -> None:
    if depth > MAX_DEPTH:
        raise ValueError("SVG ist zu tief verschachtelt.")
    tag = _local(element.tag)
    if tag in FORBIDDEN_TAGS or tag not in ALLOWED_TAGS:
        raise ValueError(f"SVG-Element nicht erlaubt: {tag}")

    for attribute in list(element.attrib):
        name = _local(attribute)
        value = element.attrib[attribute]
        if name.startswith("on") or name not in ALLOWED_ATTRIBUTES:
            del element.attrib[attribute]
            continue
        if name == "href" and not value.startswith("#"):
            raise ValueError("SVG darf keine externen Referenzen laden.")

    for child in list(element):
        _clean(child, depth + 1)


def sanitize_svg(svg: str) -> str:
    """Bereinigt SVG oder wirft ``ValueError``. Liefert kompaktes SVG zurück."""
    if len(svg) > MAX_SVG_CHARS:
        raise ValueError("SVG ist zu groß.")
    try:
        root = DefusedET.fromstring(svg)
    except Exception as exc:  # defusedxml wirft verschiedene Typen
        raise ValueError("SVG ist kein gültiges XML.") from exc

    if _local(root.tag) != "svg":
        raise ValueError("SVG muss mit <svg> beginnen.")

    _clean(root)
    ET.register_namespace("", SVG_NS)
    cleaned = ET.tostring(root, encoding="unicode")

    if len(cleaned) > MAX_SVG_CHARS:
        raise ValueError("SVG ist zu groß.")
    return cleaned
