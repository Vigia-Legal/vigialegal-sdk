from datetime import datetime, timedelta, timezone

from cliente import crear_cliente

# Guarde la hora de inicio de cada pasada y reste 5 minutos de solape en la siguiente.
desde = (datetime.now(timezone.utc) - timedelta(hours=24, minutes=5)).isoformat()
vistos: set[tuple[str, str]] = set()

with crear_cliente() as vigia:
    for proveedor in vigia.proveedores(actualizado_desde=desde):
        for doc in vigia.documentos(proveedor["rfc"], actualizado_desde=desde):
            version = (doc["id"], doc["actualizado_en"])
            if version in vistos:
                continue
            vistos.add(version)
            print(proveedor["rfc"], doc["tipo"], doc["periodo"], doc["estado"], doc["motivos"])
