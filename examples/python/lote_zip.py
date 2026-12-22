"""Lotes ZIP: disponible en sandbox; en producción próximamente."""
from pathlib import Path

from cliente import crear_cliente

with crear_cliente() as vigia:
    lote = vigia.cargar_lote(
        "AAA010101AAA",
        zip_bytes=Path("expediente.zip").read_bytes(),
        nombre_archivo="expediente.zip",
        confirmar_automaticamente=True,
        clave_externa="EXP-000123",
        idempotency_key="lote:EXP-000123",
    )
    print(lote["estado"], lote.get("error"))
    for a in lote.get("archivos", []):
        print(a["indice"], a["estado"], a["tipo"], a["periodo"], a["motivo"])
    # "propuesto" = quedan archivos por revisar: use vigia.confirmar_lote(rfc, lote["id"], archivos=[...]).
