"""Ermittelt die Client-IP hinter Caddy.

Caddy hängt die echte Peer-Adresse hinten an ``X-Forwarded-For`` an; alles davor
kann der Client frei setzen. Deshalb zählt nur das letzte Element.
"""

from __future__ import annotations


def resolve_client_ip(forwarded: str | None, peer: str | None) -> str:
    if forwarded:
        parts = [part.strip() for part in forwarded.split(",") if part.strip()]
        if parts:
            return parts[-1]
    return peer or "unknown"
