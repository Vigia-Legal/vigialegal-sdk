"""uvicorn webhooks_fastapi:app --port 3000"""
import os

from fastapi import FastAPI, Request, Response

from vigialegal import leer_evento

SECRETO = os.environ["VIGIA_WEBHOOK_SECRET"]
# Solo mientras su instalación no mande X-Vigia-Signature-256.
PERMITIR_FIRMA_ANTERIOR = os.environ.get("VIGIA_ACEPTAR_FIRMA_ANTERIOR") == "1"
app = FastAPI()
procesados: set[str] = set()  # En producción, una tabla con índice único.


@app.post("/webhooks/vigia")
async def recibir(request: Request) -> Response:
    # La firma se calcula sobre los bytes tal cual llegaron.
    firma = request.headers.get("x-vigia-signature-256")
    if firma is None and PERMITIR_FIRMA_ANTERIOR:
        firma = request.headers.get("x-vigia-signature")
    evento = leer_evento(await request.body(), firma, SECRETO, allow_legacy_signature=PERMITIR_FIRMA_ANTERIOR)
    if evento is None:
        return Response(status_code=401)
    # El id de entrega se repite en los reintentos; event_id además va dentro del cuerpo firmado.
    claves = {c for c in (request.headers.get("x-vigia-delivery-id"), evento["event_id"]) if c}
    if procesados.isdisjoint(claves):
        procesados.update(claves)
        print(evento["event_type"], evento["entity_id"])  # Encole el trabajo y conteste en menos de 10 s.
    return Response(status_code=200)
