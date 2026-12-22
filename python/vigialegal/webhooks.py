"""Verificación de webhooks de Vigía Legal.

``X-Vigia-Signature-256`` = ``t=<unix>,v1=<hex>``, con v1 = HMAC-SHA256(secreto, "<t>.<cuerpo crudo>")
y el secreto tal cual (como texto). Verifique antes de interpretar el JSON. La firma anterior,
``X-Vigia-Signature: sha256=<hex>`` (sin marca de tiempo), solo pasa con ``allow_legacy_signature``.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import time
from typing import cast

from ._types import EventoWebhook

ENCABEZADO_DE_FIRMA = "X-Vigia-Signature-256"
ENCABEZADO_DE_FIRMA_ANTERIOR = "X-Vigia-Signature"
ENCABEZADO_DE_EVENTO = "X-Vigia-Event-Type"
ENCABEZADO_DE_ENTREGA = "X-Vigia-Delivery-Id"


def _hmac(secreto: str, mensaje: bytes) -> str:
    return hmac.new(secreto.encode(), mensaje, hashlib.sha256).hexdigest()


def verificar_firma(
    cuerpo_crudo: bytes,
    firma: str | None,
    secreto: str,
    *,
    tolerancia_segundos: int = 300,
    allow_legacy_signature: bool = False,
    ahora: float | None = None,
) -> bool:
    if not firma or not secreto:
        return False
    if firma.startswith("sha256="):
        if not allow_legacy_signature:
            return False
        return hmac.compare_digest(("sha256=" + _hmac(secreto, cuerpo_crudo)).encode(), firma.encode())
    partes: dict[str, str] = {}
    for parte in firma.split(","):
        clave, _, valor = parte.strip().partition("=")
        partes.setdefault(clave, valor)
    t, v1 = partes.get("t", ""), partes.get("v1", "")
    if not (t.isascii() and t.isdigit()) or not v1:
        return False
    if abs(int(time.time() if ahora is None else ahora) - int(t)) > tolerancia_segundos:
        return False
    return hmac.compare_digest(_hmac(secreto, t.encode() + b"." + cuerpo_crudo).encode(), v1.encode())


def leer_evento(
    cuerpo_crudo: bytes,
    firma: str | None,
    secreto: str,
    *,
    tolerancia_segundos: int = 300,
    allow_legacy_signature: bool = False,
    ahora: float | None = None,
) -> EventoWebhook | None:
    """El evento, o ``None`` si la firma no coincide o expiró.

    Descarte duplicados por ``X-Vigia-Delivery-Id`` y por ``event_id``.
    """
    if not verificar_firma(
        cuerpo_crudo,
        firma,
        secreto,
        tolerancia_segundos=tolerancia_segundos,
        allow_legacy_signature=allow_legacy_signature,
        ahora=ahora,
    ):
        return None
    return cast(EventoWebhook, json.loads(cuerpo_crudo))
