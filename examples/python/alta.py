from cliente import crear_cliente
from vigialegal import VigiaError

with crear_cliente() as vigia:
    try:
        vigia.alta_de_proveedor(
            {"rfc": "AAA010101AAA", "razon_social": "Proveedor de Ejemplo, S.A. de C.V.", "contacto_nombre": "Ana Ejemplo", "contacto_correo": "ana@example.com"},
            idempotency_key="alta:AAA010101AAA",
        )
    except VigiaError as e:
        if e.code != "proveedor_existe":
            raise

    resultado = vigia.lote_de_proveedores(
        [{"rfc": "BBB020202BBB", "razon_social": "Servicios de Ejemplo, S.A. de C.V.", "contacto_nombre": "Luis Ejemplo", "contacto_correo": "luis@example.com"}]
    )
    for fila in resultado["resultados"]:
        print(fila["rfc"], fila["resultado"])
