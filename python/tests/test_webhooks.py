import hashlib
import hmac
import json

from vigialegal import leer_evento, verificar_firma

SECRETO = "secreto_de_prueba"
CUERPO = json.dumps({"event_id": "evt_1"}).encode()
AHORA = 1_800_000_000


def nueva(t: int = AHORA, cuerpo: bytes = CUERPO) -> str:
    return f"t={t},v1=" + hmac.new(SECRETO.encode(), f"{t}.".encode() + cuerpo, hashlib.sha256).hexdigest()


ANTERIOR = "sha256=" + hmac.new(SECRETO.encode(), CUERPO, hashlib.sha256).hexdigest()


def test_firma_con_marca_de_tiempo() -> None:
    assert verificar_firma(CUERPO, nueva(), SECRETO, ahora=AHORA)
    assert leer_evento(CUERPO, nueva(), SECRETO, ahora=AHORA) == {"event_id": "evt_1"}
    assert not verificar_firma(CUERPO + b" ", nueva(), SECRETO, ahora=AHORA)
    assert not verificar_firma(CUERPO, nueva(), "otro", ahora=AHORA)
    for mala in (None, "", "t=,v1=ab", f"t={AHORA}", "v1=ab", "t=abc,v1=ab"):
        assert not verificar_firma(CUERPO, mala, SECRETO, ahora=AHORA)
    # Cambiar t invalida la firma.
    assert not verificar_firma(CUERPO, nueva().replace(f"t={AHORA}", f"t={AHORA + 1}"), SECRETO, ahora=AHORA)


def test_expiracion_y_tolerancia() -> None:
    assert verificar_firma(CUERPO, nueva(AHORA - 300), SECRETO, ahora=AHORA)
    assert not verificar_firma(CUERPO, nueva(AHORA - 301), SECRETO, ahora=AHORA)
    assert not verificar_firma(CUERPO, nueva(AHORA + 301), SECRETO, ahora=AHORA)
    assert leer_evento(CUERPO, nueva(AHORA - 301), SECRETO, ahora=AHORA) is None
    assert verificar_firma(CUERPO, nueva(AHORA - 301), SECRETO, ahora=AHORA, tolerancia_segundos=600)
    assert not verificar_firma(CUERPO, nueva(), SECRETO)  # reloj real


def test_firma_anterior_solo_con_opcion() -> None:
    assert not verificar_firma(CUERPO, ANTERIOR, SECRETO)
    assert verificar_firma(CUERPO, ANTERIOR, SECRETO, allow_legacy_signature=True)
    assert not verificar_firma(CUERPO, ANTERIOR, "otro", allow_legacy_signature=True)
