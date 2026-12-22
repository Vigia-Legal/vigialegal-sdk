"""Cliente síncrono de la API de Vigía Legal."""
from __future__ import annotations

import time
import uuid
from collections.abc import Callable, Iterator, Mapping
from typing import Any, cast
from urllib.parse import quote

import httpx

from ._lotes import Correccion, Lote
from ._types import (
    AltaDeProveedor,
    ContratoDeApi,
    ContratoPublicado,
    DecisionDePago,
    DocumentoRepse,
    EstatusDeProveedor,
    ListaDeDocumentosRepse,
    ListaDeProveedores,
    Llave,
    PeticionDecisionFactura,
    PeticionDecisionOrden,
    ProveedorDadoDeAlta,
    ProveedorListado,
    ResultadoDeLoteDeProveedores,
    TiposDeDocumento,
)

TOPE_SUBIDA_DIRECTA = 4_194_304
"""Tope de la subida en una sola llamada; arriba de esto se usan dos pasos."""

_FINALES = ("propuesto", "confirmado", "error")


class VigiaError(Exception):
    """Error de la API. ``code`` es estable: rutee por él, no por el mensaje."""

    def __init__(self, status: int, code: str, message: str, param: str | None, request_id: str | None, body: object) -> None:
        super().__init__(message)
        self.status = status
        self.code = code
        self.param = param
        self.request_id = request_id
        self.body = body


class VigiaTimeoutError(Exception):
    """El sondeo superó su plazo. El lote sigue vivo: consúltelo por ``lote_id``."""

    def __init__(self, lote_id: str) -> None:
        super().__init__(f"El lote {lote_id} no terminó dentro del plazo de sondeo.")
        self.lote_id = lote_id


def _error(response: httpx.Response) -> VigiaError:
    try:
        body: Any = response.json()
    except ValueError:
        body = response.text
    raiz: dict[str, Any] = body if isinstance(body, dict) else {}
    anidado: dict[str, Any] = raiz["error"] if isinstance(raiz.get("error"), dict) else raiz
    plano = raiz.get("error") if isinstance(raiz.get("error"), str) else None
    code = str(anidado.get("code") or plano or f"http_{response.status_code}")
    return VigiaError(
        response.status_code,
        code,
        str(anidado.get("message") or code),
        anidado.get("param"),
        raiz.get("request_id") or response.headers.get("x-request-id"),
        body,
    )


def _segmento(valor: str) -> str:
    return quote(valor, safe="")


def _sin_vacios(datos: Mapping[str, object]) -> dict[str, Any]:
    return {k: v for k, v in datos.items() if v is not None}


class VigiaClient:
    """``base_url`` es la URL de SU instalación (sandbox o producción), sin ``/api/v1``.

    Si una escritura no recibe ``idempotency_key`` se genera una por llamada, que se repite en sus
    reintentos. Para reintentar desde otro proceso, pase la suya, derivada de su propio dato.
    """

    def __init__(
        self,
        base_url: str,
        api_key: str,
        *,
        max_retries: int = 3,
        max_retry_after: float = 120,
        timeout: float = 60,
        transport: httpx.BaseTransport | None = None,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        if not api_key:
            raise ValueError("Falta la llave de API.")
        self._max_retries = max_retries
        self._max_retry_after = max_retry_after
        self._sleep = sleep
        self._http = httpx.Client(
            base_url=base_url.rstrip("/"),
            headers={"Authorization": f"Bearer {api_key}"},
            timeout=timeout,
            transport=transport,
        )
        # El almacenamiento (paso 2 de una subida) no recibe la llave.
        self._almacen = httpx.Client(timeout=timeout, transport=transport)

    def close(self) -> None:
        self._http.close()
        self._almacen.close()

    def __enter__(self) -> VigiaClient:
        return self

    def __exit__(self, *_: object) -> None:
        self.close()

    def request(self, method: str, path: str, *, idempotency_key: str | None = None, **kwargs: Any) -> Any:
        """Cualquier ruta, con llave, Idempotency-Key y reintentos. Lanza ``VigiaError``."""
        headers: dict[str, str] = {}
        if method.upper() in ("POST", "PUT"):
            headers["Idempotency-Key"] = idempotency_key or str(uuid.uuid4())
        intento = 0
        while True:
            response = self._http.request(method, path, headers=headers, **kwargs)
            if intento >= self._max_retries or not self._reintentable(response):
                break
            try:
                espera = float(response.headers.get("retry-after", ""))
            except ValueError:
                espera = float(2**intento)
            if espera > self._max_retry_after:
                break
            self._sleep(espera)
            intento += 1
        if not response.is_success:
            raise _error(response)
        return response.json()

    @staticmethod
    def _reintentable(response: httpx.Response) -> bool:
        if response.status_code == 429:
            return True
        if response.status_code == 503:
            return "retry-after" in response.headers
        return response.status_code == 409 and "idempotency_en_curso" in response.text

    def llave(self) -> Llave:
        return cast(Llave, self.request("GET", "/api/v1/llave"))

    def tipos_de_documento(self) -> TiposDeDocumento:
        return cast(TiposDeDocumento, self.request("GET", "/api/v1/document-types"))

    # ── Proveedores ─────────────────────────────────────────────

    def alta_de_proveedor(self, proveedor: AltaDeProveedor, *, idempotency_key: str | None = None) -> ProveedorDadoDeAlta:
        r = self.request("POST", "/api/v1/providers", json=proveedor, idempotency_key=idempotency_key)
        return cast(ProveedorDadoDeAlta, r)

    def lote_de_proveedores(
        self, proveedores: list[AltaDeProveedor], *, idempotency_key: str | None = None
    ) -> ResultadoDeLoteDeProveedores:
        """Hasta 500 por llamada. Revise ``resultados``: el 200 no significa que todas las filas entraron."""
        r = self.request("POST", "/api/v1/providers/lotes", json={"proveedores": proveedores}, idempotency_key=idempotency_key)
        return cast(ResultadoDeLoteDeProveedores, r)

    def estatus(self, rfc: str) -> EstatusDeProveedor:
        return cast(EstatusDeProveedor, self.request("GET", f"/api/v1/providers/{_segmento(rfc)}/status"))

    def listar_proveedores(self, **filtro: str | int) -> ListaDeProveedores:
        return cast(ListaDeProveedores, self.request("GET", "/api/v1/providers", params=filtro))

    def proveedores(self, **filtro: str | int) -> Iterator[ProveedorListado]:
        """Recorre todas las páginas. Para sondear, pase ``actualizado_desde`` con 5 min de solape."""
        while True:
            pagina = self.listar_proveedores(**filtro)
            yield from pagina["proveedores"]
            cursor = pagina["siguiente_cursor"]
            if not pagina["hay_mas"] or not cursor:
                return
            filtro["cursor"] = cursor

    def guardar_contrato(
        self, rfc: str, numero: str, contrato: ContratoDeApi, *, idempotency_key: str | None = None
    ) -> ContratoPublicado:
        ruta = f"/api/v1/providers/{_segmento(rfc)}/contratos/{_segmento(numero)}"
        return cast(ContratoPublicado, self.request("PUT", ruta, json=contrato, idempotency_key=idempotency_key))

    # ── Documentos ──────────────────────────────────────────────

    def listar_documentos(self, rfc: str, **filtro: str | int) -> ListaDeDocumentosRepse:
        ruta = f"/api/v1/providers/{_segmento(rfc)}/documents"
        return cast(ListaDeDocumentosRepse, self.request("GET", ruta, params=filtro))

    def documentos(self, rfc: str, **filtro: str | int) -> Iterator[DocumentoRepse]:
        while True:
            pagina = self.listar_documentos(rfc, **filtro)
            yield from pagina["documentos"]
            cursor = pagina["siguiente_cursor"]
            if not pagina["hay_mas"] or not cursor:
                return
            filtro["cursor"] = cursor

    def documento(self, id: str) -> DocumentoRepse:
        return cast(DocumentoRepse, self.request("GET", f"/api/v1/documents/{_segmento(id)}"))

    def subir_documento(
        self,
        rfc: str,
        *,
        archivo: bytes,
        nombre_archivo: str,
        content_type: str,
        tipo: str | None = None,
        periodo: str | None = None,
        parte: int | None = None,
        empleado: str | None = None,
        contrato: str | None = None,
        reemplazar: bool | None = None,
        idempotency_key: str | None = None,
    ) -> DocumentoRepse:
        """Hasta 4 MB va en una llamada; más grande (hasta 25 MB), en dos pasos. Responde antes del veredicto."""
        ruta = f"/api/v1/providers/{_segmento(rfc)}/documents"
        campos = _sin_vacios({"tipo": tipo, "periodo": periodo, "parte": parte, "empleado": empleado, "contrato": contrato})

        if len(archivo) <= TOPE_SUBIDA_DIRECTA:
            datos = {k: str(v) for k, v in campos.items()}
            if reemplazar is not None:
                datos["reemplazar"] = "true" if reemplazar else "false"
            files = {"archivo": (nombre_archivo, archivo, content_type)}
            r = self.request("POST", ruta, data=datos, files=files, idempotency_key=idempotency_key)
            return cast(DocumentoRepse, r)

        autorizacion = self.request(
            "POST",
            f"{ruta}/subidas",
            json={**campos, "nombre_archivo": nombre_archivo, "tamano_bytes": len(archivo), "content_type": content_type},
        )
        archivo_url = self._subir_bytes(autorizacion["subida"], archivo, nombre_archivo, content_type)
        if not archivo_url:
            raise RuntimeError("La subida no devolvió archivo_url.")
        cuerpo = {**campos, "archivo_url": archivo_url, "nombre_archivo": nombre_archivo}
        if reemplazar is not None:
            cuerpo["reemplazar"] = reemplazar
        return cast(DocumentoRepse, self.request("POST", ruta, json=cuerpo, idempotency_key=idempotency_key))

    def _subir_bytes(self, subida: dict[str, Any], datos: bytes, nombre: str, content_type: str) -> str | None:
        if subida["metodo"] == "POST":
            # httpx escribe `data` antes que `files`: el archivo queda al final, como pide S3.
            files = {subida.get("campo_del_archivo", "file"): (nombre, datos, content_type)}
            response = self._almacen.post(subida["url"], data=subida.get("campos", {}), files=files)
        else:
            response = self._almacen.put(subida["url"], headers=subida.get("encabezados", {}), content=datos)
        if not response.is_success:
            raise RuntimeError(f"El almacenamiento rechazó el archivo (HTTP {response.status_code}).")
        if subida["metodo"] == "POST":
            return cast("str | None", subida.get("archivo_url"))
        return cast("str | None", response.json().get("url"))

    # ── Lotes ZIP (sandbox; en producción próximamente) ─────────

    def consultar_lote(self, rfc: str, lote_id: str) -> Lote:
        ruta = f"/api/v1/providers/{_segmento(rfc)}/documents/lotes/{_segmento(lote_id)}"
        return cast(Lote, self.request("GET", ruta))

    def cargar_lote(
        self,
        rfc: str,
        *,
        zip_bytes: bytes,
        nombre_archivo: str,
        confirmar_automaticamente: bool = False,
        clave_externa: str | None = None,
        idempotency_key: str | None = None,
        intervalo: float = 5,
        plazo: float = 600,
    ) -> Lote:
        """Abre el lote, sube el ZIP, pide el análisis y sondea hasta ``propuesto``, ``confirmado`` o ``error``.

        Con la misma ``idempotency_key`` retoma el mismo lote.
        """
        base = idempotency_key or str(uuid.uuid4())
        ruta = f"/api/v1/providers/{_segmento(rfc)}/documents/lotes"
        cuerpo = _sin_vacios(
            {
                "nombre_archivo": nombre_archivo,
                "tamano_bytes": len(zip_bytes),
                "content_type": "application/zip",
                "confirmar_automaticamente": confirmar_automaticamente,
                "clave_externa": clave_externa,
            }
        )
        creado = self.request("POST", ruta, json=cuerpo, idempotency_key=f"{base}:crear")
        lote_id = str(creado["lote"]["id"])
        # `subida` nula: el lote ya pasó de la espera del archivo; solo queda sondear.
        if creado.get("subida"):
            self._subir_bytes(creado["subida"], zip_bytes, nombre_archivo, "application/zip")
            self.request("POST", f"{ruta}/{_segmento(lote_id)}/analisis", idempotency_key=f"{base}:analisis")
        return self.esperar_lote(rfc, lote_id, intervalo=intervalo, plazo=plazo)

    def confirmar_lote(
        self,
        rfc: str,
        lote_id: str,
        *,
        archivos: list[Correccion] | None = None,
        idempotency_key: str | None = None,
        intervalo: float = 5,
        plazo: float = 600,
    ) -> Lote:
        """Confirma un lote ``propuesto``, con correcciones u omisiones opcionales, y espera el resultado."""
        ruta = f"/api/v1/providers/{_segmento(rfc)}/documents/lotes/{_segmento(lote_id)}/confirmacion"
        cuerpo = {"json": {"archivos": archivos}} if archivos else {}
        self.request("POST", ruta, idempotency_key=idempotency_key, **cuerpo)
        return self.esperar_lote(rfc, lote_id, intervalo=intervalo, plazo=plazo)

    def esperar_lote(self, rfc: str, lote_id: str, *, intervalo: float = 5, plazo: float = 600) -> Lote:
        for _ in range(max(1, int(-(-plazo // intervalo)))):
            lote = self.consultar_lote(rfc, lote_id)
            if lote["estado"] in _FINALES:
                return lote
            self._sleep(intervalo)
        raise VigiaTimeoutError(lote_id)

    # ── Gate de pago ────────────────────────────────────────────

    def decidir_factura(self, peticion: PeticionDecisionFactura) -> DecisionDePago:
        return cast(DecisionDePago, self.request("POST", "/api/v1/decisions/invoice", json=peticion))

    def decidir_orden(self, peticion: PeticionDecisionOrden) -> DecisionDePago:
        return cast(DecisionDePago, self.request("POST", "/api/v1/decisions/po", json=peticion))
