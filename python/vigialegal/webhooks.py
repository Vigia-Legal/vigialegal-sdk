"""Verificación de webhooks de Vigía Legal.

``X-Vigia-Signature`` = ``sha256=`` + HMAC-SHA256 en hexadecimal del cuerpo CRUDO, con el secreto
del endpoint tal cual (como texto). Verifique antes de interpretar el JSON.
"""
from __future__ import annotations

import hashlib
import hmac
import json
from typing import cast

from ._types import EventoWebhook

ENCABEZADO_DE_FIRMA = "X-Vigia-Signature"
ENCABEZADO_DE_EVENTO = "X-Vigia-Event-Type"
ENCABEZADO_DE_ENTREGA = "X-Vigia-Delivery-Id"


def verificar_firma(cuerpo_crudo: bytes, firma: str | None, secreto: str) -> bool:
    if not firma or not secreto:
        return False
    esperada = "sha256=" + hmac.new(secreto.encode(), cuerpo_crudo, hashlib.sha256).hexdigest()
    return hmac.compare_digest(esperada.encode(), firma.encode())


def leer_evento(cuerpo_crudo: bytes, firma: str | None, secreto: str) -> EventoWebhook | None:
    """El evento, o ``None`` si la firma no coincide. Descarte duplicados por ``event_id``."""
    if not verificar_firma(cuerpo_crudo, firma, secreto):
        return None
    return cast(EventoWebhook, json.loads(cuerpo_crudo))
