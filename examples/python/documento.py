from pathlib import Path

from cliente import crear_cliente

with crear_cliente() as vigia:
    documento = vigia.subir_documento(
        "AAA010101AAA",
        archivo=Path("opinion.pdf").read_bytes(),
        nombre_archivo="opinion.pdf",
        content_type="application/pdf",
        tipo="OPINION_SAT",
        periodo="2026-10",
    )
    # Responde antes del veredicto: sígalo con documento(id), el sondeo o los webhooks.
    print(documento["id"], documento["estado"])
