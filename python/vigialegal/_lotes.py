"""Tipos de los lotes ZIP (la referencia los declara en línea, sin componente propio)."""
from __future__ import annotations

from typing import Literal, TypedDict

EstadoDeLote = Literal["esperando_archivo", "analizando", "propuesto", "confirmando", "confirmado", "error"]


class TrabajadorDeArchivo(TypedDict, total=False):
    trabajador_id: str | None
    curp: str | None


class ArchivoDeLote(TypedDict, total=False):
    indice: int
    nombre: str
    estado: Literal["propuesto", "requiere_revision", "no_admitido", "omitido", "confirmado", "error"]
    tipo: str | None
    periodo: str | None
    trabajador: TrabajadorDeArchivo | None
    contrato_id: str | None
    confianza: Literal["alta", "media", "ninguna"]
    motivo: str | None
    detalle: str | None
    candidatos: list[str]
    representacion_impresa: str | None
    documento_id: str | None


class Lote(TypedDict, total=False):
    id: str
    estado: EstadoDeLote
    nombre_archivo: str
    tamano_bytes: int
    confirmar_automaticamente: bool
    clave_externa: str | None
    error: str | None
    archivos: list[ArchivoDeLote]
    creado_en: str
    actualizado_en: str


class Correccion(TypedDict, total=False):
    nombre: str
    indice: int
    tipo: str
    periodo: str
    empleado: str
    contrato: str
    reemplazar: bool
    omitir: bool
