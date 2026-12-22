import hashlib
import hmac
import json
from collections.abc import Callable

import httpx
import pytest

from vigialegal import TOPE_SUBIDA_DIRECTA, VigiaClient, VigiaError, VigiaTimeoutError, leer_evento, verificar_firma

PROVEEDOR = {"rfc": "AAA010101AAA", "razon_social": "Ejemplo, S.A.", "contacto_nombre": "Ana", "contacto_correo": "ana@example.com"}
RFC = "AAA010101AAA"


def cliente(guion: Callable[[httpx.Request, int], httpx.Response]):
    pedidos: list[httpx.Request] = []
    esperas: list[float] = []

    def manejar(request: httpx.Request) -> httpx.Response:
        request.read()
        pedidos.append(request)
        return guion(request, len(pedidos))

    vigia = VigiaClient("https://sandbox.example.com/", "vgl_test_ficticia", transport=httpx.MockTransport(manejar), sleep=esperas.append)
    return vigia, pedidos, esperas


def test_bearer_e_idempotencia_con_reintento_429():
    vigia, pedidos, esperas = cliente(
        lambda _r, n: httpx.Response(429, json={"error": "rate_limited"}, headers={"retry-after": "7"})
        if n == 1
        else httpx.Response(201, json={"rfc": RFC})
    )
    vigia.alta_de_proveedor(PROVEEDOR)
    assert esperas == [7]
    assert pedidos[0].headers["authorization"] == "Bearer vgl_test_ficticia"
    assert pedidos[0].headers["idempotency-key"] == pedidos[1].headers["idempotency-key"]
    assert pedidos[0].content == pedidos[1].content


def test_no_espera_un_retry_after_enorme():
    vigia, pedidos, _ = cliente(
        lambda _r, _n: httpx.Response(429, json={"code": "tope_de_escrituras"}, headers={"retry-after": "86400"})
    )
    with pytest.raises(VigiaError) as e:
        vigia.alta_de_proveedor(PROVEEDOR)
    assert e.value.code == "tope_de_escrituras" and len(pedidos) == 1


def test_forma_anidada_de_error():
    cuerpo = {"error": {"code": "proveedor_existe", "message": "Ya existe", "param": "rfc"}, "request_id": "req_1"}
    vigia, _, _ = cliente(lambda _r, _n: httpx.Response(409, json=cuerpo))
    with pytest.raises(VigiaError) as e:
        vigia.alta_de_proveedor(PROVEEDOR)
    assert (e.value.code, e.value.param, e.value.request_id) == ("proveedor_existe", "rfc", "req_1")


def test_paginacion():
    vigia, pedidos, _ = cliente(
        lambda _r, n: httpx.Response(200, json={"proveedores": [{"rfc": f"P{n}"}], "hay_mas": n == 1, "siguiente_cursor": "c2" if n == 1 else None})
    )
    assert [p["rfc"] for p in vigia.proveedores(limite=1)] == ["P1", "P2"]
    assert pedidos[1].url.params["cursor"] == "c2"


def subir(vigia: VigiaClient, tamano: int):
    return vigia.subir_documento(
        RFC, archivo=b"0" * tamano, nombre_archivo="opinion.pdf", content_type="application/pdf", tipo="OPINION_SAT", periodo="2026-10"
    )


def test_subida_directa_multipart():
    vigia, pedidos, _ = cliente(lambda _r, _n: httpx.Response(202, json={"id": "doc_1"}))
    subir(vigia, 10)
    assert len(pedidos) == 1 and b'name="archivo"; filename="opinion.pdf"' in pedidos[0].content


@pytest.mark.parametrize("metodo", ["PUT", "POST"])
def test_subida_en_dos_pasos(metodo: str):
    def guion(r: httpx.Request, _n: int) -> httpx.Response:
        if r.url.path.endswith("/subidas"):
            subida = {"metodo": metodo, "url": "https://store.example.com/x"}
            if metodo == "POST":
                subida |= {"campos": {"key": "k"}, "campo_del_archivo": "file", "archivo_url": "https://store.example.com/k"}
            return httpx.Response(201, json={"subida": subida})
        if r.url.host == "store.example.com":
            return httpx.Response(200, json={"url": "https://store.example.com/k"}) if metodo == "PUT" else httpx.Response(204)
        return httpx.Response(202, json={"id": "doc_1"})

    vigia, pedidos, _ = cliente(guion)
    subir(vigia, TOPE_SUBIDA_DIRECTA + 1)
    assert "authorization" not in pedidos[1].headers
    assert json.loads(pedidos[2].content)["archivo_url"] == "https://store.example.com/k"


def test_lote_completo():
    estados = ["analizando", "confirmando", "confirmado"]

    def guion(r: httpx.Request, _n: int) -> httpx.Response:
        if r.url.path.endswith("/documents/lotes"):
            return httpx.Response(201, json={"lote": {"id": "l1"}, "subida": {"metodo": "PUT", "url": "https://store.example.com/z"}})
        if r.url.host == "store.example.com":
            return httpx.Response(200, json={"url": "https://store.example.com/z"})
        if r.url.path.endswith("/analisis"):
            return httpx.Response(202, json={"id": "l1", "estado": "analizando"})
        return httpx.Response(200, json={"id": "l1", "estado": estados.pop(0), "archivos": []})

    vigia, pedidos, _ = cliente(guion)
    lote = vigia.cargar_lote(RFC, zip_bytes=b"PK", nombre_archivo="e.zip", confirmar_automaticamente=True, idempotency_key="exp-1")
    assert lote["estado"] == "confirmado"
    assert [pedidos[0].headers["idempotency-key"], pedidos[2].headers["idempotency-key"]] == ["exp-1:crear", "exp-1:analisis"]


def test_lote_vence_el_plazo():
    vigia, _, _ = cliente(
        lambda r, _n: httpx.Response(201, json={"lote": {"id": "l1"}, "subida": None})
        if r.method == "POST"
        else httpx.Response(200, json={"id": "l1", "estado": "analizando"})
    )
    with pytest.raises(VigiaTimeoutError):
        vigia.cargar_lote(RFC, zip_bytes=b"PK", nombre_archivo="e.zip", intervalo=1, plazo=3)


def test_firma_de_webhooks():
    cuerpo = b'{"event_id":"evt_1"}'
    firma = "sha256=" + hmac.new(b"secreto", cuerpo, hashlib.sha256).hexdigest()
    evento = leer_evento(cuerpo, firma, "secreto")
    assert evento is not None and evento["event_id"] == "evt_1"
    assert not verificar_firma(cuerpo + b" ", firma, "secreto")
    assert not verificar_firma(cuerpo, None, "secreto")
